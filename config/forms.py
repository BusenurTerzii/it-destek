from django import forms


def add_bootstrap(form):
    """Form alanlarına Bootstrap görünümü verir, hatalı alanı işaretler."""
    for name, field in form.fields.items():
        css = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
        field.widget.attrs["class"] = css + (" is-invalid" if name in form.errors else "")
