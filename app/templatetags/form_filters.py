from django import template
from builtins import abs as _builtin_abs

register = template.Library()

@register.filter
def addclass(field, css_class):
    """Add a CSS class to a form field; pass non-fields through unchanged"""
    if hasattr(field, 'as_widget'):
        return field.as_widget(attrs={"class": css_class})
    return field

@register.filter
def get_item(mapping, key):
    """Look up a value in a dict by key (templates can't use variable subscripts)."""
    try:
        return mapping.get(key)
    except AttributeError:
        return None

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
