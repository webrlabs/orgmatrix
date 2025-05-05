"""
Document-related views for the OrgMatrix application.
Includes document management, search, approval, and more.
"""

from django.shortcuts import redirect, get_object_or_404
from django.urls import reverse, reverse_lazy
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin # Import LoginRequiredMixin
from django.db.models import Q, Count
from django.http import FileResponse
from django.utils import timezone
from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView, View

from ..models import Document, DocumentTag, DocumentApproval, Project, Task, Milestone, Person
from ..forms import DocumentUploadForm, DocumentTagForm, DocumentSearchForm, DocumentApprovalForm

class DocumentListView(LoginRequiredMixin, ListView): # Add LoginRequiredMixin
    """View for listing documents with search and filter capabilities"""
    model = Document
    template_name = 'app/document_list.html'
    context_object_name = 'documents'
    paginate_by = 20
    
    def get_queryset(self):
        queryset = Document.objects.all()
        
        # Get the search form
        form = DocumentSearchForm(self.request.GET or None)
        
        # Apply search filters if form is valid
        if form.is_valid():
            # Text search
            query = form.cleaned_data.get('query')
            if query:
                queryset = queryset.filter(
                    Q(title__icontains=query) | 
                    Q(description__icontains=query) | 
                    Q(_keywords__icontains=query)
                )
            
            # Project filter
            project = form.cleaned_data.get('project')
            if project:
                queryset = queryset.filter(project=project)
            
            # Document type filter
            document_type = form.cleaned_data.get('document_type')
            if document_type:
                queryset = queryset.filter(document_type=document_type)
            
            # Status filter
            status = form.cleaned_data.get('status')
            if status:
                queryset = queryset.filter(status=status)
            
            # Tags filter
            tags = form.cleaned_data.get('tags')
            if tags:
                for tag in tags:
                    queryset = queryset.filter(tags=tag)
            
            # Date range filter
            date_from = form.cleaned_data.get('date_from')
            if date_from:
                queryset = queryset.filter(created_at__gte=date_from)
                
            date_to = form.cleaned_data.get('date_to')
            if date_to:
                queryset = queryset.filter(created_at__lte=date_to)
        
        return queryset.select_related('project', 'task', 'milestone', 'uploader').prefetch_related('tags')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['search_form'] = DocumentSearchForm(self.request.GET or None)
        
        # Add counts by status for the sidebar
        context['status_counts'] = {
            status: Document.objects.filter(status=status[0]).count()
            for status in Document.STATUS_CHOICES
        }
        
        # Add counts by document type for the sidebar
        context['type_counts'] = {
            doc_type: Document.objects.filter(document_type=doc_type[0]).count()
            for doc_type in Document.TYPE_CHOICES
        }
        
        # Get popular tags (top 10)
        context['popular_tags'] = DocumentTag.objects.annotate(
            doc_count=Count('documents')
        ).order_by('-doc_count')[:10]
        
        return context

class DocumentDetailView(LoginRequiredMixin, DetailView): # Add LoginRequiredMixin
    """View for displaying document details"""
    model = Document
    template_name = 'app/document_detail.html'
    context_object_name = 'document'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        document = self.object
        
        # Get approval history
        context['approvals'] = document.approvals.all().select_related('requested_by', 'reviewed_by').order_by('-requested_at')
        
        # Check if there's a pending approval request
        context['has_pending_approval'] = document.approvals.filter(status='pending').exists()
        
        # Get related documents (from same project or with same tags)
        related_docs = Document.objects.filter(
            Q(project=document.project) | 
            Q(tags__in=document.tags.all())
        ).exclude(id=document.id).distinct()
        context['related_documents'] = related_docs[:5]
        
        return context

class DocumentCreateView(LoginRequiredMixin, CreateView): # Add LoginRequiredMixin
    """View for uploading new documents"""
    model = Document
    form_class = DocumentUploadForm
    template_name = 'app/document_form.html'
    
    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        
        # Add uploader to form kwargs
        kwargs['uploader'] = get_object_or_404(Person, email=self.request.user.email) if hasattr(self.request, 'user') and self.request.user.is_authenticated else None
        
        # Add project, task, or milestone if provided in URL params
        if 'project_id' in self.kwargs:
            kwargs['project'] = get_object_or_404(Project, pk=self.kwargs['project_id'])
        if 'task_id' in self.kwargs:
            kwargs['task'] = get_object_or_404(Task, pk=self.kwargs['task_id'])
        if 'milestone_id' in self.kwargs:
            kwargs['milestone'] = get_object_or_404(Milestone, pk=self.kwargs['milestone_id'])
            
        return kwargs
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = 'Upload New Document'
        
        # Add context variables based on where the upload was initiated from
        if 'project_id' in self.kwargs:
            context['project'] = get_object_or_404(Project, pk=self.kwargs['project_id'])
        if 'task_id' in self.kwargs:
            context['task'] = get_object_or_404(Task, pk=self.kwargs['task_id'])
        if 'milestone_id' in self.kwargs:
            context['milestone'] = get_object_or_404(Milestone, pk=self.kwargs['milestone_id'])
            
        return context
    
    def post(self, request, *args, **kwargs):
        # Check if this is a parse request
        if 'parse_document' in request.POST:
            # Get the uploaded file from the request
            uploaded_file = request.FILES.get('file')
            
            if not uploaded_file:
                messages.error(request, "Please upload a file to parse")
                return self.get(request, *args, **kwargs)
            
            # Create temporary file
            import os
            import tempfile
            from ..llm.document_parser import process_document_with_llm
            
            # Initialize form with the request data
            form_data = {
                'title': request.POST.get('title', ''),
                'file': uploaded_file
            }
            
            # Get the uploader
            uploader = get_object_or_404(Person, email=request.user.email) if hasattr(request, 'user') and request.user.is_authenticated else None
            
            with tempfile.NamedTemporaryFile(delete=False) as temp_file:
                for chunk in uploaded_file.chunks():
                    temp_file.write(chunk)
                temp_file_path = temp_file.name
            
            try:
                # Get file extension
                file_name = uploaded_file.name
                file_extension = os.path.splitext(file_name)[1].lower()
                
                # Process document with LLM
                parsed_data = process_document_with_llm(temp_file_path, file_extension)
                
                if parsed_data:
                    # Prepare form data with parsed values
                    form_data = {
                        'title': parsed_data.get('title', request.POST.get('title', '')),
                        'description': parsed_data.get('abstract', ''),
                        'keywords': ','.join(parsed_data.get('keywords', [])),
                        'authors': ','.join(parsed_data.get('authors', [])),
                        'abstract': parsed_data.get('abstract', ''),
                        'publication_date': parsed_data.get('publication_date', ''),
                        'summary': parsed_data.get('summary', ''),
                        'key_points': '\n'.join(parsed_data.get('key_points', [])),
                        'takeaways': '\n'.join(parsed_data.get('takeaways', [])),
                        'doi': parsed_data.get('doi', ''),
                        'url': parsed_data.get('url', ''),
                        'use_llm': True
                    }
                    
                    # Set document type if available
                    doc_type = None
                    if parsed_data.get('document_type'):
                        doc_type_name = parsed_data['document_type'].lower().replace(' ', '_')
                        for choice in Document.TYPE_CHOICES:
                            if choice[0] == doc_type_name:
                                doc_type = choice[0]
                                break
                    if doc_type:
                        form_data['document_type'] = doc_type
                    
                    # Set publication venue if available
                    venue = None
                    if parsed_data.get('publication_venue'):
                        venue_name = parsed_data['publication_venue'].lower().replace(' ', '_')
                        for choice in Document.VENUE_CHOICES:
                            if choice[0] == venue_name:
                                venue = choice[0]
                                break
                    if venue:
                        form_data['publication_venue'] = venue
                    
                    # Set is_llm_processed flag
                    form_data['is_llm_processed'] = True
                    
                    messages.info(request, 'Document was successfully parsed. Please review the extracted information and click Save Document when ready.')
                else:
                    messages.warning(request, 'AI could not extract information from this document. Please fill in the fields manually.')
            except Exception as e:
                messages.error(request, f'Error processing document with AI: {str(e)}')
            finally:
                # Clean up temporary file
                try:
                    os.unlink(temp_file_path)
                except:
                    pass
            
            # Create form with the parsed data
            form_class = self.get_form_class()
            form = form_class(initial=form_data, uploader=uploader)
            
            # Add the file back to the form
            form.files = request.FILES
            
            # Set self.object to None to avoid AttributeError in get_context_data
            self.object = None
            
            return self.render_to_response(self.get_context_data(form=form))
        
        # Regular form submission
        return super().post(request, *args, **kwargs)
    
    def form_valid(self, form):
        # Make sure uploader is set
        document = form.save(commit=False)
        
        # Always set the uploader to ensure we don't get NOT NULL constraint errors
        if hasattr(self.request, 'user') and self.request.user.is_authenticated:
            document.uploader = get_object_or_404(Person, email=self.request.user.email)
        else:
            # If there's no authenticated user, handle this case
            # This could redirect to login or show an error message
            messages.error(self.request, "You must be logged in to upload documents.")
            return redirect('login')  # Redirect to login page
            
        # Set LLM processed flag if it's set in the form data
        if form.cleaned_data.get('use_llm', False):
            document.is_llm_processed = True
        
        # Save the document
        document.save()
        form.save_m2m()  # Save the many-to-many relationships
        
        self.object = document
        messages.success(self.request, f'Document "{self.object.title}" uploaded successfully.')
        return redirect(self.get_success_url())
    
    def get_success_url(self):
        # Determine where to redirect based on where the upload was initiated from
        if self.object.task:
            return reverse('task_detail', kwargs={'pk': self.object.task.pk})
        elif self.object.milestone:
            return reverse('milestone_detail', kwargs={'pk': self.object.milestone.pk})
        elif self.object.project:
            return reverse('project_detail', kwargs={'pk': self.object.project.pk})
        else:
            return reverse('document_detail', kwargs={'pk': self.object.pk})

class DocumentUpdateView(LoginRequiredMixin, UpdateView): # Add LoginRequiredMixin
    """View for editing existing documents"""
    model = Document
    form_class = DocumentUploadForm
    template_name = 'app/document_form.html'
    
    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        # Add uploader to form kwargs
        kwargs['uploader'] = self.object.uploader
        return kwargs
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = f'Edit Document: {self.object.title}'
        return context
    
    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f'Document "{self.object.title}" updated successfully.')
        return response
    
    def get_success_url(self):
        return reverse('document_detail', kwargs={'pk': self.object.pk})

class DocumentDeleteView(LoginRequiredMixin, DeleteView): # Add LoginRequiredMixin
    """View for deleting documents"""
    model = Document
    template_name = 'app/document_confirm_delete.html'
    success_url = reverse_lazy('document_list')
    
    def delete(self, request, *args, **kwargs):
        document = self.get_object()
        messages.success(request, f'Document "{document.title}" deleted successfully.')
        return super().delete(request, *args, **kwargs)

class DocumentApprovalRequestView(LoginRequiredMixin, CreateView): # Add LoginRequiredMixin
    """View for requesting document approval"""
    model = DocumentApproval
    form_class = DocumentApprovalForm
    template_name = 'app/document_approval_form.html'
    
    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        # Add document and requested_by to form kwargs
        kwargs['document'] = get_object_or_404(Document, pk=self.kwargs['pk'])
        kwargs['requested_by'] = get_object_or_404(Person, email=self.request.user.email) if hasattr(self.request, 'user') and self.request.user.is_authenticated else None
        kwargs['action'] = 'request'
        return kwargs
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['document'] = get_object_or_404(Document, pk=self.kwargs['pk'])
        context['title'] = f'Request Approval for: {context["document"].title}'
        return context
    
    def form_valid(self, form):
        # Update document status
        document = get_object_or_404(Document, pk=self.kwargs['pk'])
        document.status = 'pending_approval'
        document.save()
        
        response = super().form_valid(form)
        messages.success(self.request, f'Approval requested for document "{document.title}"')
        return response
    
    def get_success_url(self):
        return reverse('document_detail', kwargs={'pk': self.kwargs['pk']})

class DocumentApprovalReviewView(LoginRequiredMixin, UpdateView): # Add LoginRequiredMixin
    """View for reviewing document approval requests"""
    model = DocumentApproval
    form_class = DocumentApprovalForm
    template_name = 'app/document_approval_form.html'
    
    def get_object(self):
        return get_object_or_404(DocumentApproval, pk=self.kwargs['approval_id'])
    
    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        # Add action to form kwargs
        kwargs['action'] = self.kwargs['action']  # 'approve' or 'reject'
        return kwargs
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['document'] = self.object.document
        context['title'] = f'{"Approve" if self.kwargs["action"] == "approve" else "Reject"} Document: {context["document"].title}'
        context['action'] = self.kwargs['action']
        return context
    
    def form_valid(self, form):
        # Set the reviewer
        approval = form.save(commit=False)
        approval.reviewed_by = get_object_or_404(Person, email=self.request.user.email) if hasattr(self.request, 'user') and self.request.user.is_authenticated else None
        approval.reviewed_at = timezone.now()
        approval.save()
        
        action_text = "approved" if self.kwargs['action'] == 'approve' else "rejected"
        messages.success(self.request, f'Document "{approval.document.title}" has been {action_text}.')
        return super().form_valid(form)
    
    def get_success_url(self):
        return reverse('document_detail', kwargs={'pk': self.object.document.pk})

class DocumentDownloadView(LoginRequiredMixin, View): # Add LoginRequiredMixin
    """View for downloading document files"""
    def get(self, request, pk):
        document = get_object_or_404(Document, pk=pk)
        
        try:
            # Open the file in binary mode
            file = document.file
            response = FileResponse(file.open('rb'), as_attachment=True, filename=file.name.split('/')[-1])
            return response
        except Exception as e:
            messages.error(request, f'Error downloading file: {str(e)}')
            return redirect('document_detail', pk=pk)

class DocumentTagCreateView(LoginRequiredMixin, CreateView): # Add LoginRequiredMixin
    """View for creating document tags"""
    model = DocumentTag
    form_class = DocumentTagForm
    template_name = 'app/document_tag_form.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = 'Create New Tag'
        return context
    
    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f'Tag "{self.object.name}" created successfully.')
        return response
    
    def get_success_url(self):
        # If there's a 'next' parameter, redirect there
        next_url = self.request.GET.get('next')
        if next_url:
            return next_url
        
        # Otherwise, redirect to document list
        return reverse('document_list')
