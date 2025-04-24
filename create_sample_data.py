from app.models import Person
from django.db import transaction

# Clear existing data first
Person.objects.all().delete()

with transaction.atomic():
    # Create CEO
    ceo = Person.objects.create(
        name='John Smith',
        email='ceo@example.com',
        position='Chief Executive Officer',
        _skills='["Leadership", "Strategy", "Management"]'
    )
    
    # Create C-level executives
    cto = Person.objects.create(
        name='Emily Johnson',
        email='cto@example.com',
        position='Chief Technology Officer',
        supervisor=ceo,
        _skills='["Technology", "Innovation", "Architecture"]'
    )
    
    cfo = Person.objects.create(
        name='Michael Chen',
        email='cfo@example.com',
        position='Chief Financial Officer',
        supervisor=ceo,
        _skills='["Finance", "Accounting", "Budgeting"]'
    )
    
    coo = Person.objects.create(
        name='Sarah Williams',
        email='coo@example.com',
        position='Chief Operations Officer',
        supervisor=ceo,
        _skills='["Operations", "Process Improvement", "Supply Chain"]'
    )
    
    # Create department heads
    vp_eng = Person.objects.create(
        name='David Miller',
        email='vp_eng@example.com',
        position='VP of Engineering',
        supervisor=cto,
        _skills='["Software Development", "Team Leadership", "Agile"]'
    )
    
    vp_product = Person.objects.create(
        name='Lisa Rodriguez',
        email='vp_product@example.com',
        position='VP of Product',
        supervisor=cto,
        _skills='["Product Management", "UX Design", "Market Research"]'
    )
    
    # Create team members
    senior_dev = Person.objects.create(
        name='Robert Kim',
        email='senior_dev@example.com',
        position='Senior Developer',
        supervisor=vp_eng,
        _skills='["Python", "Django", "JavaScript"]'
    )
    
    junior_dev = Person.objects.create(
        name='Jessica Lee',
        email='junior_dev@example.com',
        position='Junior Developer',
        supervisor=vp_eng,
        _skills='["HTML", "CSS", "JavaScript"]'
    )
    
    product_manager = Person.objects.create(
        name='Daniel Taylor',
        email='pm@example.com',
        position='Product Manager',
        supervisor=vp_product,
        _skills='["Product Planning", "User Stories", "Roadmapping"]'
    )
    
    print(f'Created {Person.objects.count()} people in the organization chart.')
