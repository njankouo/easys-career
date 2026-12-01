"""Icônes du portfolio, dans le style choisi par le thème.

    {% load portfolio_icones %}
    {% icone "whatsapp" %}            taille 20, style du thème (variable « icones_style »)
    {% icone "email" 24 "plein" %}    taille et style imposés
"""
from django import template
from django.utils.html import format_html
from django.utils.safestring import mark_safe

register = template.Library()

# Tracés : (traits pour les styles « trait » et « arrondi », remplissage pour « plein »)
TRACES = {
    "email": ('<rect x="3" y="5" width="18" height="14" rx="3"/><path d="m4 7.5 8 5.5 8-5.5"/>',
              '<path d="M3 7.2V17a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V7.2l-8.4 5.6a1 1 0 0 1-1.2 0L3 7.2Z"/><path d="M20.6 5.6A2 2 0 0 0 19 5H5c-.6 0-1.2.2-1.6.6L12 11.3l8.6-5.7Z"/>'),
    "telephone": ('<path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2Z"/>',
                  '<path d="M5 3h4.3l2.3 5.6-2.8 1.7a10 10 0 0 0 4.9 4.9l1.7-2.8L21 14.7V19a2 2 0 0 1-2 2A17 17 0 0 1 3 5a2 2 0 0 1 2-2Z"/>'),
    "lieu": ('<path d="M12 21s-7-6.2-7-11.5A7 7 0 0 1 19 9.5C19 14.8 12 21 12 21Z"/><circle cx="12" cy="9.5" r="2.5"/>',
             '<path fill-rule="evenodd" d="M12 22s-8-6.6-8-12.5a8 8 0 0 1 16 0C20 15.4 12 22 12 22Zm0-9.5a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z"/>'),
    "telecharger": ('<path d="M12 4v11m0 0-4-4m4 4 4-4M5 20h14"/>', '<path d="M11 3h2v10.6l3.3-3.3 1.4 1.4L12 17.4l-5.7-5.7 1.4-1.4 3.3 3.3V3ZM4 19h16v2H4z"/>'),
    "partager": ('<circle cx="18" cy="5" r="2.6"/><circle cx="6" cy="12" r="2.6"/><circle cx="18" cy="19" r="2.6"/><path d="m8.3 10.8 7.4-4.3M8.3 13.2l7.4 4.3"/>',
                 '<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 10.4 6.8-4 .9 1.6-6.8 4zM8.6 13.6l.9-1.6 6.8 4-.9 1.6z"/>'),
    "fleche": ('<path d="M5 12h14m-5-5 5 5-5 5"/>', '<path d="M13.3 5.3 20 12l-6.7 6.7-1.4-1.4 4.3-4.3H4v-2h12.2l-4.3-4.3z"/>'),
    "lien": ('<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3A4 4 0 0 0 11 18.7l1-1"/>',
             '<path d="M10.6 13.4a3 3 0 0 0 4.2 0l3-3a3 3 0 0 0-4.2-4.2l-1.1 1.1-1.4-1.4 1.1-1.1a5 5 0 0 1 7 7l-3 3a5 5 0 0 1-7 0zM13.4 10.6a3 3 0 0 0-4.2 0l-3 3a3 3 0 0 0 4.2 4.2l1.1-1.1 1.4 1.4-1.1 1.1a5 5 0 0 1-7-7l3-3a5 5 0 0 1 7 0z"/>'),
    "lecture": ('<circle cx="12" cy="12" r="9"/><path d="m10 8.5 5 3.5-5 3.5z"/>', '<path fill-rule="evenodd" d="M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20Zm-2-14.2v8.4l6-4.2-6-4.2Z"/>'),
    "photo": ('<rect x="3" y="4" width="18" height="16" rx="3"/><circle cx="9" cy="10" r="2"/><path d="m21 16-5-5-9 9"/>',
              '<path fill-rule="evenodd" d="M6 3a3 3 0 0 0-3 3v12a3 3 0 0 0 3 3h12a3 3 0 0 0 3-3V6a3 3 0 0 0-3-3H6Zm3 9a2 2 0 1 0 0-4 2 2 0 0 0 0 4Zm-4 6.6 11-10.1 3 2.8V18a1 1 0 0 1-1 1H5.6l-.6-.4Z"/>'),
    "document": ('<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4M9 12h6M9 16h6"/>', '<path d="M6 2h8.4L20 7.6V22H4V2h2Zm8 1.5V8h4.5L14 3.5ZM8 12v2h8v-2H8Zm0 4v2h8v-2H8Z"/>'),
    "calendrier": ('<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M3 10h18M8 3v4M16 3v4"/>', '<path d="M7 2h2v2h6V2h2v2h2a3 3 0 0 1 3 3v2H2V7a3 3 0 0 1 3-3h2V2ZM2 11h20v8a3 3 0 0 1-3 3H5a3 3 0 0 1-3-3v-8Z"/>'),
    "etoile": ('<path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z"/>', '<path d="m12 2 3 6.2 6.8 1-4.9 4.8 1.2 6.8L12 17.6l-6.1 3.2 1.2-6.8-4.9-4.8 6.8-1z"/>'),
    "valide": ('<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>', '<path fill-rule="evenodd" d="M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20Zm-1.2-6.1 5.9-7-1.5-1.3-4.5 5.3-2.4-2.4-1.4 1.4z"/>'),
    "mallette": ('<rect x="3" y="7" width="18" height="13" rx="2.5"/><path d="M9 7V5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2M3 12h18"/>',
                 '<path d="M9 4a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2h4a3 3 0 0 1 3 3v2H2V9a3 3 0 0 1 3-3h4V4Zm2 0v2h2V4h-2ZM2 13h20v5a3 3 0 0 1-3 3H5a3 3 0 0 1-3-3v-5Z"/>'),
    "diplome": ('<path d="m2 9 10-5 10 5-10 5z"/><path d="M6 11v5c3 2 9 2 12 0v-5M22 9v6"/>', '<path d="m12 3 11 5.5-11 5.5L1 8.5zM5 12.2l7 3.5 7-3.5V17c-3.6 2.6-10.4 2.6-14 0zM21 10v6h2v-7z"/>'),
    "langue": ('<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.7 3.8 5.7 3.8 9s-1.3 6.3-3.8 9c-2.5-2.7-3.8-5.7-3.8-9S9.5 5.7 12 3Z"/>',
               '<path fill-rule="evenodd" d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20Zm-1.9 2.3A16 16 0 0 0 7.7 11H4.1a8 8 0 0 1 6-6.7ZM4.1 13h3.6a16 16 0 0 0 2.4 6.7 8 8 0 0 1-6-6.7Zm5.6 0h4.6a14 14 0 0 1-2.3 6.4 14 14 0 0 1-2.3-6.4Zm4.6-2H9.7A14 14 0 0 1 12 4.6a14 14 0 0 1 2.3 6.4Zm2 2h3.6a8 8 0 0 1-6 6.7 16 16 0 0 0 2.4-6.7Zm3.6-2h-3.6a16 16 0 0 0-2.4-6.7 8 8 0 0 1 6 6.7Z"/>'),
    "devis": ('<path d="M4 5h16v11H9l-5 4V5Z"/><path d="M8 9h8M8 12h5"/>', '<path d="M4 4h16a1 1 0 0 1 1 1v11a1 1 0 0 1-1 1H9.4L3 21.8V5a1 1 0 0 1 1-1Zm4 4v2h8V8H8Zm0 3v2h5v-2H8Z"/>'),
}
MARQUES = {  # toujours pleines
    "whatsapp": '<path d="M12 2a10 10 0 0 0-8.6 15.1L2 22l5-1.3A10 10 0 1 0 12 2Zm5.3 14.1c-.2.6-1.3 1.2-1.8 1.3-.5 0-1 .2-3.3-.7-2.8-1.1-4.5-4-4.7-4.2-.1-.2-1.1-1.5-1.1-2.9s.7-2 1-2.3c.2-.3.5-.3.7-.3h.5c.2 0 .4 0 .6.5l.9 2.1c.1.2.1.3 0 .5l-.7 1c-.1.1-.3.3-.1.6.2.3.8 1.3 1.7 2.1 1.2 1 2.1 1.4 2.4 1.5.3.1.5.1.6-.1l.9-1c.2-.3.4-.2.6-.1l2 .9c.3.1.5.2.5.3.1.2.1.7-.1 1.3Z"/>',
    "linkedin": '<path d="M4.98 3.5a2.5 2.5 0 1 1 0 5 2.5 2.5 0 0 1 0-5ZM3 9.5h4V21H3V9.5Zm7 0h3.8v1.6h.1c.5-1 1.8-2 3.8-2 4 0 4.8 2.6 4.8 6V21h-4v-5.2c0-1.3 0-2.9-1.8-2.9s-2 1.4-2 2.8V21h-4V9.5Z"/>',
    "facebook": '<path d="M14 8.5V6.8c0-.8.2-1.3 1.4-1.3H17V2.2C16.7 2.1 15.6 2 14.4 2 11.8 2 10 3.6 10 6.5v2H7.3V12H10v10h4V12h2.8l.4-3.5H14Z"/>',
    "github": '<path d="M12 2a10 10 0 0 0-3.2 19.5c.5.1.7-.2.7-.5v-1.7c-2.8.6-3.4-1.3-3.4-1.3-.4-1.2-1.1-1.5-1.1-1.5-.9-.6.1-.6.1-.6 1 .1 1.5 1 1.5 1 .9 1.6 2.4 1.1 3 .9.1-.7.4-1.1.6-1.4-2.2-.3-4.6-1.1-4.6-5 0-1.1.4-2 1-2.7-.1-.3-.4-1.3.1-2.7 0 0 .8-.3 2.8 1a9.6 9.6 0 0 1 5 0c1.9-1.3 2.7-1 2.7-1 .6 1.4.2 2.4.1 2.7.6.7 1 1.6 1 2.7 0 3.9-2.3 4.7-4.6 5 .4.3.7.9.7 1.9V21c0 .3.2.6.7.5A10 10 0 0 0 12 2Z"/>',
    "youtube": '<path d="M23 7.2a3 3 0 0 0-2.1-2.1C19 4.6 12 4.6 12 4.6s-7 0-8.9.5A3 3 0 0 0 1 7.2 31 31 0 0 0 .5 12 31 31 0 0 0 1 16.8a3 3 0 0 0 2.1 2.1c1.9.5 8.9.5 8.9.5s7 0 8.9-.5a3 3 0 0 0 2.1-2.1c.4-1.6.5-3.2.5-4.8s-.1-3.2-.5-4.8ZM9.8 15.1V8.9l5.7 3.1-5.7 3.1Z"/>',
    "instagram": '<path fill-rule="evenodd" d="M7 2h10a5 5 0 0 1 5 5v10a5 5 0 0 1-5 5H7a5 5 0 0 1-5-5V7a5 5 0 0 1 5-5Zm5 5a5 5 0 1 0 0 10 5 5 0 0 0 0-10Zm0 2a3 3 0 1 1 0 6 3 3 0 0 1 0-6Zm5.5-3.5a1.2 1.2 0 1 0 0 2.4 1.2 1.2 0 0 0 0-2.4Z"/>',
    "x": '<path d="M17.8 3h3.1l-6.8 7.8L22 21h-6.2l-4.9-6.4L5.3 21H2.2l7.3-8.3L2 3h6.4l4.4 5.8L17.8 3Z"/>',
    "telegram": '<path d="M21.5 4.3 2.9 11.5c-1.3.5-1.2 1.2-.2 1.5l4.8 1.5 1.8 5.6c.2.6.4.8.9.8.4 0 .6-.2.9-.5l2.3-2.2 4.7 3.5c.9.5 1.5.2 1.7-.8l3.1-14.6c.3-1.3-.5-1.8-1.4-1.5Z"/>',
    "tiktok": '<path d="M16.6 2h-3.3v13.3a2.9 2.9 0 1 1-2-2.8V9.2a6.2 6.2 0 1 0 5.3 6.1V8.6a7.6 7.6 0 0 0 4.4 1.4V6.7a4.4 4.4 0 0 1-4.4-4.7Z"/>',
}


@register.simple_tag(takes_context=True)
def icone(context, nom, taille=20, style=None):
    style = style or context.get("icones_style") or "trait"
    titre = format_html('<title>{}</title>', nom)
    if nom in MARQUES:
        return mark_safe(f'<svg class="ico ico-{nom}" width="{int(taille)}" height="{int(taille)}" viewBox="0 0 24 24" '
                         f'fill="currentColor" aria-hidden="true" focusable="false">{MARQUES[nom]}</svg>')
    trait, plein = TRACES.get(nom, TRACES["lien"])
    if style == "plein":
        return mark_safe(f'<svg class="ico ico-{nom}" width="{int(taille)}" height="{int(taille)}" viewBox="0 0 24 24" '
                         f'fill="currentColor" aria-hidden="true" focusable="false">{plein}</svg>')
    epaisseur = "2.3" if style == "arrondi" else "1.7"
    return mark_safe(f'<svg class="ico ico-{nom}" width="{int(taille)}" height="{int(taille)}" viewBox="0 0 24 24" fill="none" '
                     f'stroke="currentColor" stroke-width="{epaisseur}" stroke-linecap="round" stroke-linejoin="round" '
                     f'aria-hidden="true" focusable="false">{trait}</svg>')


@register.simple_tag
def icones_disponibles():
    return sorted(list(TRACES) + list(MARQUES))
