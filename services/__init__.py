"""
Services — Modular tag enforcement handlers for Tencent Cloud resource types.

Each module scans all resources of its type across configured regions and
enforces that the standard Tagger* tag set is present.  Missing tags are
added with default values; existing tag keys are never overwritten.
"""
