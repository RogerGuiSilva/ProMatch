import html


def escape_html(valor) -> str:
    if valor is None:
        return ""
    return html.escape(str(valor), quote=True)


def tags_html(items: list[str], css_class: str) -> str:
    classe = escape_html(css_class)
    return "".join(f"<span class='{classe}'>{escape_html(item)}</span>" for item in items)


def badge_metodo(method: str) -> str:
    classe = "badge-metodo ia" if method == "ia" else "badge-metodo"
    rotulo = "IA semântica" if method == "ia" else "Fuzzy match"
    return f"<span class='{classe}'>{escape_html(rotulo)}</span>"


def badge_status(status: str) -> str:
    classe = {
        "Pendente": "pendente",
        "Em análise": "em-analise",
        "Aprovado": "aprovado",
        "Recusado": "recusado",
    }.get(status, "pendente")
    return f"<span class='badge-status {classe}'>{escape_html(status)}</span>"


def subtitulo_html(texto: str) -> str:
    return f"<div class='subtitulo'>{escape_html(texto)}</div>"


def texto_suave_html(texto: str) -> str:
    return f"<span class='texto-suave'>{escape_html(texto)}</span>"


def timeline_item_html(status: str, tempo: str) -> str:
    return (
        f"<div class='timeline-item'>{badge_status(status)} "
        f"{texto_suave_html(tempo)}</div>"
    )
