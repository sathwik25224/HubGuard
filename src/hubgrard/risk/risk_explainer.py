"""Fixed explanations for configuration changes, never exploitation claims."""

REASONS = {
    "UNKNOWN_TO_EXPLICIT_WRITE": "Previously unknown access is now explicitly write; this is not a proven increase.",
    "PERMISSION_UNKNOWN": "At least one permission state is unknown; manual investigation is needed.",
    "PERMISSION_REDUCED": "The declaration requests less access; validate operational impact.",
    "PERMISSION_REMOVED": "The job or workflow was removed from a complete snapshot; its declaration is absent.",
    "PERMISSION_INCREASED": "Declared access increased. Review scope, triggers and action trust; exploitation is not established.",
    "PERMISSION_ADDED": "A new job or workflow introduces this declared access.",
    "PERMISSION_UNCHANGED": "The declared level is unchanged; execution context may still differ.",
    "PERMISSION_SOURCE_CHANGED": "The permission declaration moved between job, workflow or default configuration.",
}
