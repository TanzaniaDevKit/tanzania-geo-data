"""Exceptions raised by the build tooling."""


class TzGeoError(Exception):
    """Base class for every expected failure in the tooling."""


class SourceError(TzGeoError):
    """The source file is missing, malformed, or differs from its pinned checksum."""


class CorrectionError(TzGeoError):
    """A correction is malformed, stale, or does not match the source."""


class RegistryError(TzGeoError):
    """The identifier registry is inconsistent or an identifier cannot be assigned."""


class BuildError(TzGeoError):
    """The source contains a problem that no documented correction covers."""
