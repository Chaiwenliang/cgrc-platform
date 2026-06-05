from cgrc.core.enums import AuthorVisibility, PublicVisibility, Scene


def initial_visibility(scene: Scene) -> tuple[PublicVisibility, AuthorVisibility]:
    if scene == Scene.COMMENT:
        return PublicVisibility.HIDDEN, AuthorVisibility.VISIBLE
    if scene == Scene.POST:
        return PublicVisibility.UNDER_REVIEW, AuthorVisibility.VISIBLE
    if scene == Scene.AD:
        return PublicVisibility.HIDDEN, AuthorVisibility.VISIBLE
    raise ValueError(f"unsupported scene: {scene}")
