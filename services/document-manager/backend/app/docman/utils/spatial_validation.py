import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, List, Optional

from app.docman.utils.geomark_helper import BC_ALBERS_SRID

BC_INTERSECT_ERROR_FRAGMENT = 'intersect the Province of British Columbia'
OUT_OF_AREA_ERROR_FRAGMENT = 'outside the valid area'
MAX_ERROR_LENGTH = 1000
TEMPORARY_FAILURE_MESSAGE = (
    'Something went wrong while validating the spatial data. Please try again.')


class ValidationStatus(str, Enum):
    VALID = 'VALID'
    INVALID = 'INVALID'
    UNABLE_TO_VALIDATE = 'UNABLE_TO_VALIDATE'


@dataclass
class ValidationChecks:
    """The pass/fail flags shown to the user. None means the check could not run."""
    in_bc: Optional[bool] = None
    bc_albers: Optional[bool] = None
    file_size_gt_0: Optional[bool] = None
    total_area_gt_0: Optional[bool] = None
    missing_extensions: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    source_srid: Optional[str] = None
    source_bc_albers: Optional[bool] = None
    dimensions_dropped: Optional[bool] = None
    vertices_simplified: Optional[bool] = None
    # Validation could not finish for reasons unrelated to the uploaded files.
    temporary_failure: Optional[bool] = None
    # Geomark's own metadata (isValid, isSimple, isRobust, area, ...), passed through as-is.
    metadata: dict = field(default_factory=dict)

    _OPTIONAL_KEYS = ('source_srid', 'source_bc_albers', 'dimensions_dropped', 'vertices_simplified',
                      'temporary_failure')

    def record_geomark_error(self, error_text, srid=None):
        """Flag the checks that a Geomark rejection message points at."""
        error_lower = (error_text or '').lower()
        if srid and srid != BC_ALBERS_SRID:
            self.bc_albers = False
        if BC_INTERSECT_ERROR_FRAGMENT.lower() in error_lower:
            self.in_bc = False
        elif OUT_OF_AREA_ERROR_FRAGMENT in error_lower:
            self.bc_albers = False

    def to_dict(self):
        checks = dict(self.metadata)
        checks.update({
            'in_bc': self.in_bc,
            'bc_albers': self.bc_albers,
            'file_size_gt_0': self.file_size_gt_0,
            'total_area_gt_0': self.total_area_gt_0,
            'missing_extensions': self.missing_extensions,
            'warnings': self.warnings,
        })
        for key in self._OPTIONAL_KEYS:
            if getattr(self, key) is not None:
                checks[key] = getattr(self, key)
        return checks


@dataclass
class ValidationOutcome:
    status: ValidationStatus
    error: Optional[str] = None
    geomark_id: Optional[str] = None


class SpatialValidationFailure(Exception):
    """Stops the pipeline early with the outcome to report."""

    def __init__(self, status, error):
        super().__init__(error)
        self.outcome = ValidationOutcome(status, error)


def temporary_failure(checks, geomark_id=None):
    """Outcome for a service hiccup, so the user is asked to retry rather than fix their files."""
    checks.temporary_failure = True
    return ValidationOutcome(
        ValidationStatus.UNABLE_TO_VALIDATE, TEMPORARY_FAILURE_MESSAGE, geomark_id)


@dataclass(frozen=True)
class MetadataRule:
    """A finding derived from Geomark's geometry metadata."""
    applies: Callable[[dict], bool]
    message: Callable[[dict], str]
    blocking: bool


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


METADATA_RULES = (
    MetadataRule(lambda m: m.get('isSimple') is False,
                 lambda m: 'Geometry is not simple.', blocking=False),
    MetadataRule(lambda m: m.get('isRobust') is False,
                 lambda m: 'Geometry is not robust.', blocking=False),
    MetadataRule(lambda m: m.get('isValid') is False,
                 lambda m: str(m.get('validationError') or 'Geometry is not valid'), blocking=True),
    MetadataRule(lambda m: _is_number(m.get('area')) and m['area'] <= 0,
                 lambda m: 'Total geometry area must be greater than 0.', blocking=True),
)


def can_verify_metadata(metadata):
    """Validity must be reported, and so must area unless the geometry is already invalid."""
    if not metadata or not isinstance(metadata.get('isValid'), bool):
        return False
    return metadata['isValid'] is False or _is_number(metadata.get('area'))


def evaluate_metadata(metadata):
    """Return (warnings, errors) for the rules that apply to the metadata."""
    findings = [(rule.blocking, rule.message(metadata))
                for rule in METADATA_RULES if rule.applies(metadata)]
    warnings = [message for blocking, message in findings if not blocking]
    errors = [message for blocking, message in findings if blocking]
    return warnings, errors


def projection_warning(srid):
    source = f'EPSG:{srid}' if srid else 'an unrecognized coordinate system'
    return f'BC Albers (EPSG:{BC_ALBERS_SRID}) is preferred; this file uses {source}.'


def is_out_of_area_error(error_text):
    return OUT_OF_AREA_ERROR_FRAGMENT in (error_text or '').lower()


def clean_geomark_error(error_text):
    """Geomark echoes the whole geometry as WKT in some errors; keep the reason only."""
    if is_out_of_area_error(error_text):
        return ('Geomark could not validate the coordinates in the declared coordinate system. '
                'Check that the .prj matches the coordinates and that Geomark supports this CRS.')
    cleaned = re.sub(r'SRID=\d+;[A-Z ]+\(.*?\)\)+', '[geometry omitted]', error_text or '',
                     flags=re.DOTALL)
    return cleaned.strip()
