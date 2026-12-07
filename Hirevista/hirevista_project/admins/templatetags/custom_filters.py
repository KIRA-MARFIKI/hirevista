from django import template

register = template.Library()

@register.filter(name='match_percentage_class')
def match_percentage_class(value):
    """
    Returns a CSS class based on the match percentage value.
    - >= 75%: 'high-match' (green)
    - 50-74%: 'medium-match' (yellow)
    - < 50%: 'low-match' (red)
    """
    try:
        percentage = float(value)
        if percentage >= 75:
            return 'high-match'
        elif percentage >= 50:
            return 'medium-match'
        else:
            return 'low-match'
    except (ValueError, TypeError):
        return ''

@register.filter(name='class_name_equals')
def class_name_equals(value, arg):
    """
    Filter untuk memeriksa apakah nama class sebuah objek sama dengan string argumen.
    Contoh penggunaan: {{ my_object|class_name_equals:"MyClass" }}
    """
    if hasattr(value, '__class__'):
        return value.__class__.__name__ == arg
    return False

@register.filter(name='greaterthan')
def greaterthan(value, arg):
    """
    Filter untuk memeriksa apakah nilai lebih besar dari argumen.
    Contoh penggunaan: {{ value|greaterthan:60 }}
    """
    try:
        return float(value) > float(arg)
    except (ValueError, TypeError):
        return False

@register.filter(name='get_item')
def get_item(obj, attr_name):
    """
    Filter untuk mengakses atribut objek secara dinamis di template.
    Contoh penggunaan: {{ obj|get_item:'attribute_name' }}
    """
    if hasattr(obj, str(attr_name)):
        return getattr(obj, attr_name, '')
    return ''