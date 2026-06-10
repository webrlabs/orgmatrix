from django import forms
from django.core.exceptions import ValidationError
import json

from .models import WorkflowStep, Document, Person
from .enhanced_workflow_models import AIPromptTemplate

class AIActionStepForm(forms.ModelForm):
    """Form for AI action workflow steps"""
    
    prompt_template_id = forms.ModelChoiceField(
        queryset=AIPromptTemplate.objects.filter(is_public=True),
        required=False,
        label="Use Saved Prompt Template",
        empty_label="-- Custom Prompt --"
    )
    
    class Meta:
        model = WorkflowStep
        fields = [
            'name', 'description', 'step_order', 'is_required', 'days_to_complete',
            'ai_prompt', 'ai_system_prompt', 'ai_max_tokens', 'ai_temperature',
            'ai_context_mapping'
        ]
        widgets = {
            'description': forms.Textarea(attrs={'rows': 2}),
            'ai_prompt': forms.Textarea(attrs={
                'rows': 6, 
                'class': 'code-editor',
                'placeholder': 'Enter your prompt template. Use {{variable}} for dynamic content.'
            }),
            'ai_system_prompt': forms.Textarea(attrs={
                'rows': 3, 
                'class': 'code-editor',
                'placeholder': 'Optional: Guide the AI behavior with a system prompt.'
            }),
            'ai_context_mapping': forms.HiddenInput(),
        }
    
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        workflow = kwargs.pop('workflow', None)
        super().__init__(*args, **kwargs)
        
        # Add user's private templates to queryset if user is provided
        if user:
            self.fields['prompt_template_id'].queryset = (
                AIPromptTemplate.objects.filter(is_public=True) |
                AIPromptTemplate.objects.filter(created_by=user)
            ).order_by('name')
        
        # Load context mapping as JSON
        instance = kwargs.get('instance')
        if instance and hasattr(instance, 'ai_context_mapping'):
            self.initial['ai_context_mapping'] = json.dumps(
                instance.ai_context_mapping, indent=2
            )
        
        # Load available steps for context mapping if workflow is provided
        if workflow:
            self.workflow = workflow
    
    def clean_ai_context_mapping(self):
        """Validate and convert context mapping from JSON string to dict"""
        mapping_str = self.cleaned_data.get('ai_context_mapping')
        if not mapping_str:
            return {}
        
        try:
            mapping = json.loads(mapping_str)
            if not isinstance(mapping, dict):
                raise ValidationError("Context mapping must be a JSON object")
            return mapping
        except json.JSONDecodeError:
            raise ValidationError("Invalid JSON format for context mapping")
    
    def clean(self):
        """Custom validation to ensure prompt is provided either directly or via template"""
        cleaned_data = super().clean()
        prompt_template_id = cleaned_data.get('prompt_template_id')
        ai_prompt = cleaned_data.get('ai_prompt')
        
        if not prompt_template_id and not ai_prompt:
            self.add_error('ai_prompt', "Either select a prompt template or enter a custom prompt")
        
        return cleaned_data


class ApprovalStepForm(forms.ModelForm):
    """Form for approval workflow steps"""
    
    assignee = forms.ModelChoiceField(
        queryset=Person.objects.all(),
        required=False,
        label="Assigned To",
        empty_label="-- Select Assignee --"
    )
    
    class Meta:
        model = WorkflowStep
        fields = [
            'name', 'description', 'step_order', 'is_required', 'days_to_complete'
        ]
        widgets = {
            'description': forms.Textarea(attrs={'rows': 2}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # Load assignee from instance if available
        instance = kwargs.get('instance')
        if instance and hasattr(instance, 'assignee_id'):
            try:
                self.initial['assignee'] = Person.objects.get(id=instance.assignee_id)
            except Person.DoesNotExist:
                pass
    
    def save(self, commit=True):
        """Save assignee ID to step"""
        instance = super().save(commit=False)
        
        assignee = self.cleaned_data.get('assignee')
        if assignee:
            instance.assignee_id = assignee.id
        
        if commit:
            instance.save()
        
        return instance


class ConditionalStepForm(forms.ModelForm):
    """Form for conditional branching workflow steps"""
    
    condition_json = forms.CharField(
        widget=forms.Textarea(attrs={
            'rows': 6, 
            'class': 'code-editor',
            'placeholder': '{"conditions": [{"variable": "step_1.output", "operator": "contains", "value": "approved", "next_step_order": 3}]}'
        }),
        required=False,
        label="Condition Logic (JSON)"
    )
    
    class Meta:
        model = WorkflowStep
        fields = [
            'name', 'description', 'step_order', 'is_required'
        ]
        widgets = {
            'description': forms.Textarea(attrs={'rows': 2}),
        }
    
    def __init__(self, *args, **kwargs):
        workflow = kwargs.pop('workflow', None)
        super().__init__(*args, **kwargs)
        
        # Store workflow for step order validation
        self.workflow = workflow
        
        # Load condition logic from instance if available
        instance = kwargs.get('instance')
        if instance and hasattr(instance, 'condition_logic'):
            self.initial['condition_json'] = json.dumps(
                instance.condition_logic, indent=2
            )
    
    def clean_condition_json(self):
        """Validate and convert condition logic from JSON string to dict"""
        logic_str = self.cleaned_data.get('condition_json')
        if not logic_str:
            return {}
        
        try:
            logic = json.loads(logic_str)
            if not isinstance(logic, dict):
                raise ValidationError("Condition logic must be a JSON object")
                
            # Validate the format
            if 'conditions' not in logic or not isinstance(logic['conditions'], list):
                raise ValidationError("Condition logic must contain a 'conditions' array")
                
            # Validate each condition
            for i, condition in enumerate(logic['conditions']):
                if not isinstance(condition, dict):
                    raise ValidationError(f"Condition {i+1} must be an object")
                    
                required_fields = ['variable', 'operator', 'value']
                for field in required_fields:
                    if field not in condition:
                        raise ValidationError(f"Condition {i+1} missing required field '{field}'")
                
                # Validate operator
                valid_operators = ['equals', 'not_equals', 'contains', 'greater_than', 'less_than']
                if condition['operator'] not in valid_operators:
                    raise ValidationError(
                        f"Condition {i+1} has invalid operator '{condition['operator']}'. "
                        f"Valid operators are: {', '.join(valid_operators)}"
                    )
                
                # Validate next_step_order if provided
                if 'next_step_order' in condition:
                    if not isinstance(condition['next_step_order'], int) or condition['next_step_order'] < 1:
                        raise ValidationError(f"Condition {i+1} has invalid next_step_order, must be a positive integer")
                    
                    # Validate next_step_order is within range if workflow is provided
                    if self.workflow:
                        max_order = self.workflow.steps.count()
                        if condition['next_step_order'] > max_order:
                            raise ValidationError(
                                f"Condition {i+1} has next_step_order {condition['next_step_order']}, "
                                f"but workflow only has {max_order} steps"
                            )
            
            return logic
            
        except json.JSONDecodeError:
            raise ValidationError("Invalid JSON format for condition logic")
    
    def save(self, commit=True):
        """Save condition logic to step"""
        instance = super().save(commit=False)
        
        instance.condition_logic = self.cleaned_data.get('condition_json', {})
        
        if commit:
            instance.save()
        
        return instance


class NotificationStepForm(forms.ModelForm):
    """Form for notification workflow steps"""
    
    recipients = forms.ModelMultipleChoiceField(
        queryset=Person.objects.all(),
        required=False,
        widget=forms.SelectMultiple(attrs={'class': 'select2'}),
        label="Recipients"
    )
    
    notification_subject = forms.CharField(
        max_length=200,
        required=True,
        label="Email Subject",
        widget=forms.TextInput(attrs={
            'placeholder': 'Document {{document.title}} requires your attention'
        })
    )
    
    notification_message = forms.CharField(
        widget=forms.Textarea(attrs={
            'rows': 6,
            'placeholder': (
                'Hello,\n\n'
                'The document "{{document.title}}" has been processed.\n'
                'Results: {{step_1.output}}\n\n'
                'Please review at your earliest convenience.\n\n'
                'Thank you'
            )
        }),
        required=True,
        label="Email Message"
    )
    
    class Meta:
        model = WorkflowStep
        fields = [
            'name', 'description', 'step_order', 'is_required'
        ]
        widgets = {
            'description': forms.Textarea(attrs={'rows': 2}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # Load notification details from instance if available
        instance = kwargs.get('instance')
        if instance:
            if hasattr(instance, 'notification_recipients'):
                try:
                    self.initial['recipients'] = Person.objects.filter(
                        id__in=instance.notification_recipients
                    )
                except:
                    pass
            
            if hasattr(instance, 'notification_subject'):
                self.initial['notification_subject'] = instance.notification_subject
                
            if hasattr(instance, 'notification_message'):
                self.initial['notification_message'] = instance.notification_message
    
    def save(self, commit=True):
        """Save notification details to step"""
        instance = super().save(commit=False)
        
        recipients = self.cleaned_data.get('recipients')
        if recipients:
            instance.notification_recipients = [person.id for person in recipients]
        else:
            instance.notification_recipients = []
            
        instance.notification_subject = self.cleaned_data.get('notification_subject', '')
        instance.notification_message = self.cleaned_data.get('notification_message', '')
        
        if commit:
            instance.save()
        
        return instance


class AIPromptTestForm(forms.Form):
    """Form for testing AI prompts before adding them to workflows"""
    
    prompt_template = forms.CharField(
        widget=forms.Textarea(attrs={
            'rows': 6,
            'class': 'form-control code-editor',
            'placeholder': 'Enter your prompt here. Use {{variable}} syntax for placeholders.'
        }),
        required=True,
        label="Prompt Template"
    )
    
    system_prompt = forms.CharField(
        widget=forms.Textarea(attrs={
            'rows': 3,
            'class': 'form-control code-editor',
            'placeholder': 'Optional: Guide the AI behavior with a system prompt.'
        }),
        required=False,
        label="System Prompt (Optional)"
    )
    
    max_tokens = forms.IntegerField(
        min_value=10,
        max_value=8000,
        initial=2000,
        required=True,
        widget=forms.NumberInput(attrs={'class': 'form-control'}),
        label="Max Tokens"
    )
    
    temperature = forms.FloatField(
        min_value=0.0,
        max_value=1.0,
        initial=0.7,
        required=True,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'step': '0.1'
        }),
        label="Temperature"
    )
    
    context_json = forms.CharField(
        widget=forms.Textarea(attrs={
            'rows': 5,
            'class': 'form-control code-editor',
            'placeholder': '{\n  "name": "John Doe",\n  "company": "Acme Inc.",\n  "project": "Website Redesign"\n}'
        }),
        required=True,
        initial='{}',
        label="Context Variables (JSON)"
    )
    
    document = forms.ModelChoiceField(
        queryset=Document.objects.all(),
        required=False,
        empty_label="-- Select a document (optional) --",
        label="Test with Document"
    )
    
    def clean_context_json(self):
        """Validate context JSON"""
        context_str = self.cleaned_data.get('context_json')
        if not context_str:
            return {}
        
        try:
            context = json.loads(context_str)
            if not isinstance(context, dict):
                raise ValidationError("Context must be a JSON object")
            return context
        except json.JSONDecodeError:
            raise ValidationError("Invalid JSON format for context")


