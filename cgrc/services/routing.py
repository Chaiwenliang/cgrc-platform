from dataclasses import dataclass, field

DEFAULT_BUNDLE = "default"


@dataclass
class RoutingConfig:
    tag_to_bundle: dict[str, str] = field(default_factory=dict)

    def resolve_bundle(self, tags: list[str]) -> str:
        if not tags:
            return DEFAULT_BUNDLE
        for tag in sorted(tags):
            if tag in self.tag_to_bundle:
                return self.tag_to_bundle[tag]
        return DEFAULT_BUNDLE


def is_special_path(bundle: str) -> bool:
    return bundle != DEFAULT_BUNDLE
