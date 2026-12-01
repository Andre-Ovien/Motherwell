from django import template

register = template.Library()


@register.simple_block_tag
def capture_title(content):
    """Reuse the page's title block in the browser tab and workspace header."""
    return content
