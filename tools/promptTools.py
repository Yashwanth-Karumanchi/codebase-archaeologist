def renderPrompt(
    template: str,
    values: dict[str, object],
) -> str:
    """Render only explicit prompt placeholders without touching JSON braces."""

    renderedPrompt = template

    for key, value in values.items():
        renderedPrompt = renderedPrompt.replace(
            "{" + key + "}",
            str(value),
        )

    return renderedPrompt