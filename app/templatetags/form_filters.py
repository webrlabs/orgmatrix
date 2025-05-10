from django import template
from builtins import abs as _builtin_abs

register = template.Library()

@register.filter
def addclass(field, css_class):
    """Add a CSS class to the field"""
    return field.as_widget(attrs={"class": css_class})

@register.filter
def dictsumattr(value, arg):
    """Sum a particular attribute value across all objects in a list/queryset"""
    if not value:
        return 0
    
    total = 0
    for item in value:
        total += getattr(item, arg, 0)
    return total

@register.filter
def abs(value):
    """Return the absolute value of a number"""
    try:
        return _builtin_abs(int(value))
    except (ValueError, TypeError):
        try:
            return _builtin_abs(float(value))
        except (ValueError, TypeError):
            return value
