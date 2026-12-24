"""
ODEModel intermediate representation (IR).

The IR mirrors SBML Level 3 Version 2 Core (Release 2). Every class corresponds to an
SBML component; section and page numbers refer to the specification PDF in
``docs/reference/spec/``. Formulas are strings in the syntax documented in
:mod:`ode2sbml.converters.mathml_utils`.

Defaults: optional spec attributes that are new in 0.2 default to ``None`` (unset).
Fields that existed in 0.1.x keep their 0.1.x constructor defaults so that existing
code and JSON keep working (decision DEC-004).
"""

from __future__ import annotations

import re
import warnings
from collections.abc import Iterable
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, field_validator, model_validator

#: Version of the IR JSON schema. 0.1.x JSON has no ``schema_version`` (DEC-007).
SCHEMA_VERSION = "0.2"

# SBML SId (spec §3.1.7 p. 13)
_SBML_SID_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
# SBOTerm (spec §3.1.12 p. 14)
_SBO_RE = re.compile(r"^SBO:\d{7}$")
# XML ID / NCName, ASCII subset (spec §3.1.6 p. 12)
_XML_ID_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.\-]*$")

#: Reserved base unit names (spec §4.4.2 Table 2 p. 44).
BASE_UNITS = frozenset(
    """ampere avogadro becquerel candela coulomb dimensionless farad gram gray henry hertz
    item joule katal kelvin kilogram litre lumen lux metre mole newton ohm pascal radian
    second siemens sievert steradian tesla volt watt weber""".split()
)

#: Unit ids defined implicitly by ode2sbml 0.1.x; still accepted and declared on use.
LEGACY_UNITS: dict[str, list[tuple[str, float, int, float]]] = {
    # id: [(kind, exponent, scale, multiplier), ...]
    "time": [("second", 1, 0, 1.0)],
    "substance": [("mole", 1, 0, 1.0)],
    "volume": [("litre", 1, 0, 1.0)],
    "concentration": [("mole", 1, 0, 1.0), ("litre", -1, 0, 1.0)],
    "rate": [("mole", 1, 0, 1.0), ("second", -1, 0, 1.0)],
    "per_second": [("second", -1, 0, 1.0)],
    "per_mole_per_second": [("mole", -1, 0, 1.0), ("second", -1, 0, 1.0)],
}

#: MIRIAM qualifiers (spec §6.5 pp. 103-104), as libsbml constant names.
BQB_QUALIFIERS = frozenset(
    """BQB_IS BQB_HAS_PART BQB_IS_PART_OF BQB_IS_VERSION_OF BQB_HAS_VERSION BQB_IS_HOMOLOG_TO
    BQB_IS_DESCRIBED_BY BQB_IS_ENCODED_BY BQB_ENCODES BQB_OCCURS_IN BQB_HAS_PROPERTY
    BQB_IS_PROPERTY_OF BQB_HAS_TAXON""".split()
)
BQM_QUALIFIERS = frozenset(
    "BQM_IS BQM_IS_DESCRIBED_BY BQM_IS_DERIVED_FROM BQM_IS_INSTANCE_OF BQM_HAS_INSTANCE".split()
)


def _validate_sbml_id(v: str, field_name: str = "id") -> str:
    """Raise ValueError if *v* is not a valid SBML SId (rule 10310)."""
    if not isinstance(v, str) or not _SBML_SID_RE.match(v):
        raise ValueError(
            f"{field_name} '{v}' is not a valid SBML SId "
            "(must match ^[A-Za-z_][A-Za-z0-9_]*$)."
        )
    return v


def _opt_sid(v: str | None, what: str) -> str | None:
    return None if v is None else _validate_sbml_id(v, what)


# ---------------------------------------------------------------------------
# SBase (spec §3.2 pp. 14-18)
# ---------------------------------------------------------------------------


class CVTerm(BaseModel):
    """A MIRIAM controlled-vocabulary term (spec §6.5): qualifier + resource URIs."""

    model_config = ConfigDict(extra="forbid")

    qualifier: str  # e.g. "BQB_IS", "BQM_IS_DESCRIBED_BY" (also "bqbiol:is", "bqmodel:is")
    resources: list[str]

    @field_validator("qualifier")
    @classmethod
    def _qualifier(cls, v: str) -> str:
        if ":" in v:  # bqbiol:isPartOf -> BQB_IS_PART_OF
            prefix, name = v.split(":", 1)
            snake = re.sub(r"(?<!^)(?=[A-Z])", "_", name).upper()
            v = {"bqbiol": "BQB_", "bqmodel": "BQM_"}.get(prefix, "?") + snake
        if v not in BQB_QUALIFIERS | BQM_QUALIFIERS:
            raise ValueError(f"unknown MIRIAM qualifier '{v}'")
        return v

    @field_validator("resources")
    @classmethod
    def _resources(cls, v: list[str]) -> list[str]:
        if not v:
            raise ValueError("a CVTerm needs at least one resource URI")
        return v


def _sympy_to_text(v: Any, reserved: Iterable[str] = ()) -> Any:
    """SymPy objects (also as dict keys) → IR formula strings; recurse into containers.

    *reserved* are ids in scope: constants are never printed with a spelling one of
    them shadows (DEC-011). ``from_sympy`` passes every id of the model it builds.
    """
    import sympy as sp

    if isinstance(v, sp.Basic):
        from .converters.mathml_utils import sympy_to_formula

        if isinstance(v, sp.Symbol) and not getattr(v, "definition_url", None):
            return v.name
        return sympy_to_formula(v, time_name="t", reserved=reserved)
    if isinstance(v, dict):
        return {_sympy_to_text(k, reserved): _sympy_to_text(x, reserved) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return type(v)(_sympy_to_text(x, reserved) for x in v)
    return v


class SBase(BaseModel):
    """Attributes and sub-elements common to all SBML components (spec §3.2)."""

    model_config = ConfigDict(extra="forbid", validate_assignment=False)

    name: str | None = None
    metaid: str | None = None
    sbo_term: str | None = None
    notes: str | None = None  # plain text or XHTML (spec §3.2.5)
    annotations: list[CVTerm] = Field(default_factory=list)  # MIRIAM RDF (spec §6)
    annotation_xml: str | None = None  # other annotation content, kept verbatim

    @field_validator("metaid")
    @classmethod
    def _metaid(cls, v: str | None) -> str | None:
        if v is not None and not _XML_ID_RE.match(v):
            raise ValueError(f"metaid '{v}' is not a valid XML ID (rule 10309)")
        return v

    @field_validator("sbo_term", mode="before")
    @classmethod
    def _sbo(cls, v: Any) -> str | None:
        if v is None:
            return None
        if isinstance(v, int):
            v = f"SBO:{v:07d}"
        if not isinstance(v, str) or not _SBO_RE.match(v):
            raise ValueError(f"sboTerm '{v}' must look like 'SBO:0000123' (rule 10308)")
        return v

    @field_validator("notes", mode="before")
    @classmethod
    def _notes(cls, v: Any) -> str | None:
        return v or None

    @model_validator(mode="before")
    @classmethod
    def _sympy_inputs(cls, data: Any) -> Any:
        """Accept SymPy expressions wherever a formula string is expected."""
        return _sympy_to_text(data)


# ---------------------------------------------------------------------------
# Units (spec §4.4 pp. 42-46)
# ---------------------------------------------------------------------------


class Unit(SBase):
    """A (possibly scaled) base unit: ``(multiplier · 10^scale · kind)^exponent``."""

    kind: str
    exponent: float = 1.0
    scale: int = 0
    multiplier: float = 1.0

    @field_validator("kind")
    @classmethod
    def _kind(cls, v: str) -> str:
        if v not in BASE_UNITS:
            raise ValueError(f"Unit kind '{v}' is not a base unit (spec Table 2)")
        return v


class UnitDefinition(SBase):
    """A named unit (UnitSId namespace, spec §4.4.1)."""

    id: str
    units: list[Unit] = Field(default_factory=list)

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        _validate_sbml_id(v, "UnitDefinition id")
        if v in BASE_UNITS:
            raise ValueError(f"UnitDefinition id '{v}' redefines a base unit (rule 20401)")
        return v


# ---------------------------------------------------------------------------
# Model history (spec §6.6 p. 105)
# ---------------------------------------------------------------------------


class Creator(BaseModel):
    model_config = ConfigDict(extra="forbid")

    family_name: str | None = None
    given_name: str | None = None
    email: str | None = None
    organisation: str | None = None


_W3CDTF_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(Z|[+-]\d{2}:\d{2})$")


class ModelHistory(BaseModel):
    """Creators and dates (W3CDTF, e.g. ``2026-12-24T10:00:00Z``)."""

    model_config = ConfigDict(extra="forbid")

    creators: list[Creator] = Field(default_factory=list)
    created: str | None = None
    modified: list[str] = Field(default_factory=list)

    @field_validator("created")
    @classmethod
    def _created(cls, v: str | None) -> str | None:
        if v is not None and not _W3CDTF_RE.match(v):
            raise ValueError(f"created date '{v}' is not W3CDTF (YYYY-MM-DDThh:mm:ssZ)")
        return v

    @field_validator("modified")
    @classmethod
    def _modified(cls, v: list[str]) -> list[str]:
        for d in v:
            if not _W3CDTF_RE.match(d):
                raise ValueError(f"modified date '{d}' is not W3CDTF")
        return v


# ---------------------------------------------------------------------------
# FunctionDefinition (spec §4.3 pp. 40-42)
# ---------------------------------------------------------------------------


class FunctionDefinition(SBase):
    """``id = lambda(arguments..., formula)``. The body may only use its arguments."""

    id: str
    arguments: list[str] = Field(default_factory=list)
    formula: str | None = None

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        return _validate_sbml_id(v, "FunctionDefinition id")

    @field_validator("arguments")
    @classmethod
    def _args(cls, v: list[str]) -> list[str]:
        for a in v:
            _validate_sbml_id(a, "FunctionDefinition argument")
        if len(set(v)) != len(v):
            raise ValueError("FunctionDefinition arguments must be distinct")
        return v


# ---------------------------------------------------------------------------
# Compartment (spec §4.5 pp. 46-49)
# ---------------------------------------------------------------------------


class Compartment(SBase):
    """A compartment."""

    id: str
    spatial_dimensions: float | None = 3.0
    size: float | None = 1.0
    units: str | None = "litre"
    constant: bool = True

    @model_validator(mode="before")
    @classmethod
    def _units_follow_dimensions(cls, data: Any) -> Any:
        data = _sympy_to_text(data)
        # The 0.1.x default "litre" only fits 3-D compartments (rules 20507-20509).
        if isinstance(data, dict) and "units" not in data:
            sd = data.get("spatial_dimensions", 3.0)
            if sd is None or float(sd) != 3.0:
                data = dict(data)
                data["units"] = None
        return data

    @field_validator("id")
    @classmethod
    def validate_id(cls, v: str) -> str:
        return _validate_sbml_id(v, "Compartment id")


# ---------------------------------------------------------------------------
# Species (spec §4.6 pp. 49-53)
# ---------------------------------------------------------------------------


class Species(SBase):
    """
    A species.

    ``initial_value`` (0.1.x) is an alias of ``initial_amount``. If only
    ``initial_concentration`` is given and ``has_only_substance_units`` is not,
    the species is a concentration species (``has_only_substance_units=False``).
    """

    id: str
    compartment: str
    initial_amount: float | None = None
    initial_concentration: float | None = None
    units: str | None = "mole"  # SBML substanceUnits
    has_only_substance_units: bool = True
    boundary_condition: bool = False
    constant: bool = False
    conversion_factor: str | None = None

    @model_validator(mode="before")
    @classmethod
    def _legacy(cls, data: Any) -> Any:
        data = _sympy_to_text(data)
        if isinstance(data, dict) and "initial_value" in data:
            data = dict(data)
            iv = data.pop("initial_value")
            if iv is not None:
                if data.get("initial_amount") is not None:
                    raise ValueError("give initial_value or initial_amount, not both")
                data["initial_amount"] = iv
        if (
            isinstance(data, dict)
            and data.get("initial_concentration") is not None
            and "has_only_substance_units" not in data
        ):
            data = dict(data)
            data["has_only_substance_units"] = False
        return data

    @field_validator("id")
    @classmethod
    def validate_id(cls, v: str) -> str:
        return _validate_sbml_id(v, "Species id")

    @model_validator(mode="after")
    def _exclusive(self) -> Species:
        if self.initial_amount is not None and self.initial_concentration is not None:
            raise ValueError(
                f"Species '{self.id}': initial_amount and initial_concentration are "
                "mutually exclusive (rule 20609)"
            )
        return self

    @property
    def initial_value(self) -> float | None:
        """0.1.x alias of :attr:`initial_amount`."""
        return self.initial_amount

    @initial_value.setter
    def initial_value(self, v: float | None) -> None:
        self.initial_amount = v


# ---------------------------------------------------------------------------
# Parameter (spec §4.7 pp. 53-56)
# ---------------------------------------------------------------------------


class Parameter(SBase):
    """A global parameter."""

    id: str
    value: float | None = None
    units: str | None = "dimensionless"
    constant: bool = True

    @field_validator("id")
    @classmethod
    def validate_id(cls, v: str) -> str:
        return _validate_sbml_id(v, "Parameter id")


# ---------------------------------------------------------------------------
# InitialAssignment, rules, constraints (spec §4.8-4.10)
# ---------------------------------------------------------------------------


class InitialAssignment(SBase):
    """``symbol = formula`` at t = 0 (spec §4.8)."""

    id: str | None = None
    symbol: str
    formula: str | None = None

    @field_validator("id")
    @classmethod
    def _id(cls, v):
        return _opt_sid(v, "InitialAssignment id")


class RateRule(SBase):
    """``d(variable)/dt = formula`` (spec §4.9.4)."""

    id: str | None = None
    variable: str
    formula: str | None

    @field_validator("id")
    @classmethod
    def _id(cls, v):
        return _opt_sid(v, "RateRule id")


class AssignmentRule(SBase):
    """``variable = formula`` at all times (spec §4.9.3)."""

    id: str | None = None
    variable: str
    formula: str | None

    @field_validator("id")
    @classmethod
    def _id(cls, v):
        return _opt_sid(v, "AssignmentRule id")


class AlgebraicRule(SBase):
    """``0 = formula`` (spec §4.9.2)."""

    id: str | None = None
    formula: str | None

    @field_validator("id")
    @classmethod
    def _id(cls, v):
        return _opt_sid(v, "AlgebraicRule id")


class Constraint(SBase):
    """A boolean condition that should hold during simulation (spec §4.10)."""

    id: str | None = None
    formula: str | None = None
    message: str | None = None  # plain text or XHTML

    @field_validator("id")
    @classmethod
    def _id(cls, v):
        return _opt_sid(v, "Constraint id")


# ---------------------------------------------------------------------------
# Reactions (spec §4.11 pp. 68-79)
# ---------------------------------------------------------------------------


class SpeciesReference(SBase):
    """Reactant or product. ``id`` (if set) denotes the stoichiometry in formulas."""

    id: str | None = None
    species: str
    stoichiometry: float | None = None
    constant: bool = True

    @field_validator("id")
    @classmethod
    def _id(cls, v):
        return _opt_sid(v, "SpeciesReference id")


class ModifierSpeciesReference(SBase):
    id: str | None = None
    species: str

    @field_validator("id")
    @classmethod
    def _id(cls, v):
        return _opt_sid(v, "ModifierSpeciesReference id")


class LocalParameter(SBase):
    """A parameter scoped to one KineticLaw; shadows global ids (spec §4.11.6)."""

    id: str
    value: float | None = None
    units: str | None = None

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        return _validate_sbml_id(v, "LocalParameter id")


class KineticLaw(SBase):
    """Reaction rate in extent/time (spec §4.11.5)."""

    formula: str | None = None
    local_parameters: list[LocalParameter] = Field(default_factory=list)

    @model_validator(mode="after")
    def _unique_local_ids(self) -> KineticLaw:
        ids = [lp.id for lp in self.local_parameters]
        dup = sorted({i for i in ids if ids.count(i) > 1})
        if dup:
            raise ValueError(
                f"Duplicate local parameter id(s) {dup} in one kinetic law (spec §3.3.1 p. 18, "
                "rule 10303)."
            )
        return self


class Reaction(SBase):
    id: str
    reversible: bool = False
    compartment: str | None = None
    reactants: list[SpeciesReference] = Field(default_factory=list)
    products: list[SpeciesReference] = Field(default_factory=list)
    modifiers: list[ModifierSpeciesReference] = Field(default_factory=list)
    kinetic_law: KineticLaw | None = None

    @model_validator(mode="before")
    @classmethod
    def _convenience(cls, data: Any) -> Any:
        data = _sympy_to_text(data)
        """Accept ``{"A": 2}`` / ``["A"]`` for species lists and a string kinetic law."""
        if not isinstance(data, dict):
            return data
        data = dict(data)
        for key in ("reactants", "products"):
            v = data.get(key)
            if isinstance(v, dict):
                data[key] = [{"species": s, "stoichiometry": float(n)} for s, n in v.items()]
            elif isinstance(v, list):
                data[key] = [
                    {"species": x, "stoichiometry": 1.0} if isinstance(x, str) else x for x in v
                ]
        mods = data.get("modifiers")
        if isinstance(mods, list):
            data["modifiers"] = [{"species": x} if isinstance(x, str) else x for x in mods]
        kl = data.get("kinetic_law")
        if isinstance(kl, str):
            data["kinetic_law"] = {"formula": kl}
        return data

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        return _validate_sbml_id(v, "Reaction id")


# ---------------------------------------------------------------------------
# Events (spec §4.12 pp. 79-91)
# ---------------------------------------------------------------------------


class Trigger(SBase):
    """Event trigger. Defaults ``initial_value=False``, ``persistent=True`` are the
    values 0.1.x hard-coded (DEC-004); the spec makes both required."""

    formula: str | None = None
    initial_value: bool = False
    persistent: bool = True


class Delay(SBase):
    formula: str | None = None


class Priority(SBase):
    formula: str | None = None


class EventAssignment(SBase):
    id: str | None = None
    variable: str
    formula: str | None = None

    @field_validator("id")
    @classmethod
    def _id(cls, v):
        return _opt_sid(v, "EventAssignment id")


def _as_math(v: Any, cls):
    """Coerce a number/string/dict into a math-carrying sub-object (Delay/Priority/Trigger)."""
    if v is None or isinstance(v, cls):
        return v
    if isinstance(v, (int, float)):
        return {"formula": repr(float(v)) if isinstance(v, float) else str(v)}
    if isinstance(v, str):
        return {"formula": v}
    return v


class Event(SBase):
    """
    An SBML event.

    Convenience inputs: ``trigger`` may be a formula string, ``delay``/``priority``
    numbers or strings, and ``assignments`` a ``{variable: formula}`` dict.
    """

    id: str | None = None
    use_values_from_trigger_time: bool = True
    trigger: Trigger | None = None
    priority: Priority | None = None
    delay: Delay | None = None
    assignments: list[EventAssignment] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _convenience(cls, data: Any) -> Any:
        data = _sympy_to_text(data)
        if isinstance(data, EventTrigger):
            data = data.to_event_dict()
        if not isinstance(data, dict):
            return data
        data = dict(data)
        if "trigger_formula" in data:  # 0.1.x EventTrigger JSON
            tf = data.pop("trigger_formula")
            data.setdefault("trigger", tf)
        data["trigger"] = _as_math(data.get("trigger"), Trigger)
        if "delay" in data:
            d = data["delay"]
            if isinstance(d, (int, float)) and not isinstance(d, bool) and d == 0:
                data["delay"] = None  # 0.1.x: delay 0.0 meant "no delay"
            else:
                data["delay"] = _as_math(d, Delay)
        if "priority" in data:
            data["priority"] = _as_math(data["priority"], Priority)
        a = data.get("assignments")
        if isinstance(a, dict):
            data["assignments"] = [{"variable": k, "formula": str(f)} for k, f in a.items()]
        return data

    @field_validator("id")
    @classmethod
    def _id(cls, v):
        return _opt_sid(v, "Event id")

    @property
    def trigger_formula(self) -> str | None:
        return self.trigger.formula if self.trigger else None

    def assignment_dict(self) -> dict[str, str | None]:
        return {a.variable: a.formula for a in self.assignments}


class EventTrigger(BaseModel):
    """
    0.1.x event class, kept for backward compatibility.

    New code should use :class:`Event`. An ``EventTrigger`` placed in
    ``ODEModel.events`` is converted to an :class:`Event`. The extra keyword
    arguments map to the :class:`Event`/:class:`Trigger` attributes.
    """

    model_config = ConfigDict(extra="forbid")

    trigger_formula: str
    assignments: dict[str, str]
    delay: float | str = 0.0
    id: str | None = None
    priority: float | str | None = None
    persistent: bool = True
    initial_value: bool = False
    use_values_from_trigger_time: bool = True

    def to_event_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "id": self.id,
            "trigger": {
                "formula": self.trigger_formula,
                "persistent": self.persistent,
                "initial_value": self.initial_value,
            },
            "delay": self.delay,
            "assignments": dict(self.assignments),
            "use_values_from_trigger_time": self.use_values_from_trigger_time,
        }
        if self.priority is not None:
            d["priority"] = self.priority
        return d

    def to_event(self) -> Event:
        return Event.model_validate(self.to_event_dict())


# ---------------------------------------------------------------------------
# Model (spec §4.2 pp. 36-40)
# ---------------------------------------------------------------------------


class ODEModel(SBase):
    """
    The central intermediate representation: one SBML ``<model>``.

    Construction validates the model against the Appendix A rules that can be
    decided from the IR (see ``docs/reference/spec-coverage-appendix-a.md``), and
    normalises it:

    * an AssignmentRule target that is not declared anywhere becomes a Parameter
      with ``constant=False`` and no value (fixes D1);
    * a component targeted by a rule, an event assignment or an algebraic rule whose
      ``constant`` flag was left at its default is made non-constant; an explicit
      ``constant=True`` is an error (rules 20903, 20904, 21212).
    """

    schema_version: str = SCHEMA_VERSION
    id: str | None = None
    name: str | None = None
    function_definitions: list[FunctionDefinition] = Field(default_factory=list)
    unit_definitions: list[UnitDefinition] = Field(default_factory=list)
    compartments: list[Compartment] = Field(default_factory=list)
    species: list[Species] = Field(default_factory=list)
    parameters: list[Parameter] = Field(default_factory=list)
    initial_assignments: list[InitialAssignment] = Field(default_factory=list)
    rate_rules: list[RateRule] = Field(default_factory=list)
    assignment_rules: list[AssignmentRule] = Field(default_factory=list)
    algebraic_rules: list[AlgebraicRule] = Field(default_factory=list)
    constraints: list[Constraint] = Field(default_factory=list)
    reactions: list[Reaction] = Field(default_factory=list)
    events: list[Event] = Field(default_factory=list)
    time_units: str | None = "second"
    substance_units: str | None = "mole"
    volume_units: str | None = "litre"
    area_units: str | None = None
    length_units: str | None = "metre"
    extent_units: str | None = "mole"
    conversion_factor: str | None = None
    history: ModelHistory | None = None
    #: Names that denote the time csymbol in formulas (spec §3.4.6).
    time_symbols: list[str] = Field(default_factory=lambda: ["t", "time"])
    #: Name that denotes the avogadro csymbol in formulas (``None`` to disable).
    avogadro_symbol: str | None = "avogadro"

    # -- construction --------------------------------------------------------

    _legacy_input: bool = PrivateAttr(default=False)

    @model_validator(mode="before")
    @classmethod
    def _migrate(cls, data: Any) -> Any:
        """Convert 0.1.x ``EventTrigger`` objects in ``events``."""
        data = _sympy_to_text(data)
        if not isinstance(data, dict):
            return data
        data = dict(data)
        evs = data.get("events")
        if isinstance(evs, list):
            data["events"] = [e.to_event_dict() if isinstance(e, EventTrigger) else e for e in evs]
        return data

    def __init__(self, **data: Any) -> None:
        # `__legacy__` is set by from_json for 0.1.x JSON (no schema_version), whose
        # explicit constant=True flags on rule targets are migrated, not rejected.
        legacy = bool(data.pop("__legacy__", False))
        super().__init__(**data)
        self._legacy_input = legacy
        self._normalise_and_validate()

    @classmethod
    def model_validate(cls, obj: Any, **kwargs: Any) -> ODEModel:  # type: ignore[override]
        if isinstance(obj, dict):
            obj = dict(obj)
            if "schema_version" not in obj:
                obj["__legacy__"] = True
            return cls(**obj)
        return super().model_validate(obj, **kwargs)

    @classmethod
    def model_validate_json(cls, json_data: Any, **kwargs: Any) -> ODEModel:  # type: ignore[override]
        import json

        return cls.model_validate(json.loads(json_data))

    @field_validator("id")
    @classmethod
    def validate_id(cls, v: str | None) -> str | None:
        return _opt_sid(v, "Model id")

    # -- id tables -----------------------------------------------------------

    def _sid_owners(self) -> list[tuple[str, str]]:
        """(id, kind) for every SBase id in the single SId namespace (spec §3.3.1)."""
        out: list[tuple[str, str]] = []
        add = out.append
        for f in self.function_definitions:
            add((f.id, "function definition"))
        for c in self.compartments:
            add((c.id, "compartment"))
        for s in self.species:
            add((s.id, "species"))
        for p in self.parameters:
            add((p.id, "parameter"))
        for x in self.initial_assignments:
            if x.id:
                add((x.id, "initial assignment"))
        for r in list(self.rate_rules) + list(self.assignment_rules) + list(self.algebraic_rules):
            if r.id:
                add((r.id, "rule"))
        for c in self.constraints:
            if c.id:
                add((c.id, "constraint"))
        for r in self.reactions:
            add((r.id, "reaction"))
            for sr in list(r.reactants) + list(r.products) + list(r.modifiers):
                if sr.id:
                    add((sr.id, "species reference"))
        for v in self.implicit_parameter_ids():
            add((v, "assignment-rule variable"))
        for e in self.events:
            if e.id:
                add((e.id, "event"))
            for ea in e.assignments:
                if ea.id:
                    add((ea.id, "event assignment"))
        return out

    def _collect_ids(self) -> list[str]:
        return [i for i, _ in self._sid_owners()]

    def species_reference_ids(self) -> set[str]:
        return {
            sr.id
            for r in self.reactions
            for sr in list(r.reactants) + list(r.products)
            if sr.id
        }

    def _math_ids(self) -> set[str]:
        """Ids that may appear as ``ci`` in model formulas (spec §3.4.3)."""
        return self._declared_math_ids() | {ar.variable for ar in self.assignment_rules}

    def _declared_math_ids(self) -> set[str]:
        ids = {c.id for c in self.compartments}
        ids |= {s.id for s in self.species}
        ids |= {p.id for p in self.parameters}
        ids |= {r.id for r in self.reactions}
        ids |= self.species_reference_ids()
        return ids

    def function_ids(self) -> set[str]:
        return {f.id for f in self.function_definitions}

    def unit_ids(self) -> set[str]:
        return {u.id for u in self.unit_definitions}

    def _find_variable(self, sid: str):
        for coll in (self.compartments, self.species, self.parameters):
            for x in coll:
                if x.id == sid:
                    return x
        for r in self.reactions:
            for sr in list(r.reactants) + list(r.products):
                if sr.id == sid:
                    return sr
        if sid in self.implicit_parameter_ids():
            return Parameter(id=sid, units=None, constant=False)
        return None

    # -- validation ------------------------------------------------------------

    def _normalise_and_validate(self) -> None:
        self._check_namespaces()
        self._declare_assignment_targets()
        self._check_references()
        self._check_targets()
        self._check_species_rules()
        self._check_formulas()

    def _check_namespaces(self) -> None:
        seen: dict[str, str] = {}
        for sid, kind in self._sid_owners():
            if sid in seen:
                raise ValueError(
                    f"Duplicate ID '{sid}' ({seen[sid]} and {kind}): all components share "
                    "one SId namespace (spec §3.3.1, rule 10301)."
                )
            seen[sid] = kind
        for tsym in self.time_symbols:
            if tsym in seen:
                raise ValueError(
                    f"'{tsym}' is a {seen[tsym]} id but also a time symbol; rename the "
                    "component or set ODEModel.time_symbols (spec §3.4.6)."
                )
        if self.avogadro_symbol and self.avogadro_symbol in seen:
            raise ValueError(
                f"'{self.avogadro_symbol}' is a {seen[self.avogadro_symbol]} id but also the "
                "avogadro symbol; set ODEModel.avogadro_symbol to another name or None."
            )
        uids: set[str] = set()
        for u in self.unit_definitions:
            if u.id in uids:
                raise ValueError(f"Duplicate UnitDefinition id '{u.id}' (rule 10302)")
            uids.add(u.id)
        metaids: set[str] = set()
        for obj in self._all_sbase():
            if obj.metaid:
                if obj.metaid in metaids:
                    raise ValueError(f"Duplicate metaid '{obj.metaid}' (rule 10307)")
                metaids.add(obj.metaid)
        for r in self.reactions:
            if r.kinetic_law:
                lids = [lp.id for lp in r.kinetic_law.local_parameters]
                if len(set(lids)) != len(lids):
                    raise ValueError(
                        f"Reaction '{r.id}': duplicate local parameter ids (rule 10303)"
                    )

    def _all_sbase(self) -> Iterable[SBase]:
        yield self
        for coll in (
            self.function_definitions, self.unit_definitions, self.compartments,
            self.species, self.parameters, self.initial_assignments, self.rate_rules,
            self.assignment_rules, self.algebraic_rules, self.constraints,
        ):
            yield from coll
        for ud in self.unit_definitions:
            yield from ud.units
        for r in self.reactions:
            yield r
            yield from r.reactants
            yield from r.products
            yield from r.modifiers
            if r.kinetic_law:
                yield r.kinetic_law
                yield from r.kinetic_law.local_parameters
        for e in self.events:
            yield e
            for sub in (e.trigger, e.delay, e.priority):
                if sub is not None:
                    yield sub
            yield from e.assignments

    def implicit_parameter_ids(self) -> list[str]:
        """AssignmentRule targets not declared as any component (0.1.x intermediates).

        The writer declares each one as a Parameter with ``constant=False`` and no
        value (fixes D1; spec §4.9.3 p. 62, rule 20901).
        """
        declared = self._declared_math_ids()
        out: list[str] = []
        for ar in self.assignment_rules:
            if ar.variable not in declared and ar.variable not in out:
                out.append(ar.variable)
        return out

    def _declare_assignment_targets(self) -> None:
        for v in self.implicit_parameter_ids():
            _validate_sbml_id(v, "AssignmentRule variable")

    def _check_references(self) -> None:
        comps = {c.id for c in self.compartments}
        species = {s.id for s in self.species}
        params = {p.id: p for p in self.parameters}
        if self.species and not self.compartments:
            raise ValueError(
                "A model with species must define at least one compartment (rule 20204)."
            )
        for s in self.species:
            if s.compartment not in comps:
                raise ValueError(
                    f"Species '{s.id}' references unknown compartment '{s.compartment}' "
                    "(rule 20601)."
                )
        for r in self.reactions:
            if r.compartment is not None and r.compartment not in comps:
                raise ValueError(f"Reaction '{r.id}': unknown compartment (rule 21107)")
            for sr in list(r.reactants) + list(r.products) + list(r.modifiers):
                if sr.species not in species:
                    raise ValueError(
                        f"Reaction '{r.id}' references unknown species '{sr.species}' "
                        "(rule 21111)."
                    )
        cfs = [("Model", self.conversion_factor)] + [
            (f"Species '{s.id}'", s.conversion_factor) for s in self.species
        ]
        for owner, cf in cfs:
            if cf is None:
                continue
            if cf not in params:
                raise ValueError(f"{owner}: conversionFactor '{cf}' is not a parameter (rule 20216)")
            if not params[cf].constant:
                raise ValueError(f"{owner}: conversionFactor '{cf}' must be constant (rule 20705)")
        # Unit references (rule 10313)
        known_units = BASE_UNITS | self.unit_ids() | set(LEGACY_UNITS)
        for where, u in self._unit_refs():
            if u is not None and u not in known_units:
                raise ValueError(f"{where}: unknown unit '{u}' (rule 10313)")

    def _unit_refs(self) -> Iterable[tuple[str, str | None]]:
        for attr in ("time_units", "substance_units", "volume_units", "area_units",
                     "length_units", "extent_units"):
            yield f"Model.{attr}", getattr(self, attr)
        for c in self.compartments:
            yield f"Compartment '{c.id}'", c.units
        for s in self.species:
            yield f"Species '{s.id}'", s.units
        for p in self.parameters:
            yield f"Parameter '{p.id}'", p.units
        for r in self.reactions:
            if r.kinetic_law:
                for lp in r.kinetic_law.local_parameters:
                    yield f"LocalParameter '{r.id}.{lp.id}'", lp.units

    def _targets(self) -> list[tuple[str, str]]:
        """(variable, construct) for every rule / event-assignment target."""
        out = [(r.variable, "rate rule") for r in self.rate_rules]
        out += [(r.variable, "assignment rule") for r in self.assignment_rules]
        for e in self.events:
            out += [(a.variable, "event assignment") for a in e.assignments]
        return out

    def _check_targets(self) -> None:
        rule_vars: dict[str, str] = {}
        for var, kind in [(r.variable, "rate rule") for r in self.rate_rules] + [
            (r.variable, "assignment rule") for r in self.assignment_rules
        ]:
            if var in rule_vars:
                raise ValueError(
                    f"'{var}' is the target of more than one rule (rule 10304)."
                )
            rule_vars[var] = kind
        ia_syms: set[str] = set()
        for ia in self.initial_assignments:
            if ia.symbol in ia_syms:
                raise ValueError(f"Two initial assignments for '{ia.symbol}' (rule 20802)")
            ia_syms.add(ia.symbol)
            if self._find_variable(ia.symbol) is None:
                raise ValueError(
                    f"InitialAssignment symbol '{ia.symbol}' must be a compartment, species, "
                    "species reference or parameter (rule 20801)."
                )
            if rule_vars.get(ia.symbol) == "assignment rule":
                raise ValueError(
                    f"'{ia.symbol}' has both an initial assignment and an assignment rule "
                    "(rule 20803)."
                )
        for e in self.events:
            seen: set[str] = set()
            for a in e.assignments:
                if a.variable in seen:
                    raise ValueError(
                        f"Event '{e.id or '?'}' assigns '{a.variable}' twice (rule 10305)."
                    )
                seen.add(a.variable)
                if rule_vars.get(a.variable) == "assignment rule":
                    raise ValueError(
                        f"'{a.variable}' is both an assignment-rule and an event-assignment "
                        "target (rule 10306)."
                    )
        rules = {"rate rule": 20902, "assignment rule": 20901, "event assignment": 21211}
        const_rules = {"rate rule": 20904, "assignment rule": 20903, "event assignment": 21212}
        legacy = self._legacy_input
        for var, kind in self._targets():
            obj = self._find_variable(var)
            if obj is None:
                raise ValueError(
                    f"The {kind} target '{var}' must be a compartment, species, species "
                    f"reference or parameter of the model (rule {rules[kind]})."
                )
            if obj.constant:
                if "constant" in obj.model_fields_set and not legacy:
                    raise ValueError(
                        f"The {kind} target '{var}' is declared constant=True "
                        f"(rule {const_rules[kind]})."
                    )
                obj.constant = False

    def _check_species_rules(self) -> None:
        """Rules 20610 and 20611 (spec §4.6.6 Table 4 p. 52)."""
        rule_targets = {r.variable for r in self.rate_rules} | {
            r.variable for r in self.assignment_rules
        }
        by_id = {s.id: s for s in self.species}
        for r in self.reactions:
            for sr in list(r.reactants) + list(r.products):
                s = by_id[sr.species]
                if s.boundary_condition:
                    continue
                if s.constant:
                    raise ValueError(
                        f"Species '{s.id}' is constant and not a boundary species, so it "
                        f"cannot be a reactant or product of '{r.id}' (rule 20611)."
                    )
                if s.id in rule_targets:
                    raise ValueError(
                        f"Species '{s.id}' takes part in reaction '{r.id}' and is a rule "
                        "target; make it a boundary species (rule 20610)."
                    )

    # -- formula checks ----------------------------------------------------------

    def iter_formulas(self) -> Iterable[tuple[str, str | None, set[str]]]:
        """(location, formula, extra allowed symbols) for every model formula."""
        for x in self.initial_assignments:
            yield f"initial assignment for '{x.symbol}'", x.formula, set()
        for r in self.rate_rules:
            yield f"rate rule for '{r.variable}'", r.formula, set()
        for r in self.assignment_rules:
            yield f"assignment rule for '{r.variable}'", r.formula, set()
        for i, r in enumerate(self.algebraic_rules):
            yield f"algebraic rule #{i + 1}", r.formula, set()
        for i, c in enumerate(self.constraints):
            yield f"constraint #{i + 1}", c.formula, set()
        for r in self.reactions:
            if r.kinetic_law:
                local = {lp.id for lp in r.kinetic_law.local_parameters}
                yield f"kinetic law of '{r.id}'", r.kinetic_law.formula, local
        for i, e in enumerate(self.events):
            label = e.id or f"#{i + 1}"
            for sub, what in ((e.trigger, "trigger"), (e.delay, "delay"), (e.priority, "priority")):
                if sub is not None:
                    yield f"{what} of event {label}", sub.formula, set()
            for a in e.assignments:
                yield f"event {label} assignment to '{a.variable}'", a.formula, set()

    def _check_formulas(self) -> None:
        from .converters.mathml_utils import formula_symbols, parse_formula, units_in_formula

        math_ids = self._math_ids()
        fdefs = {f.id: f for f in self.function_definitions}
        known_units = BASE_UNITS | self.unit_ids() | set(LEGACY_UNITS)
        assigned = {t for t, _ in self._targets()}

        def check(where: str, formula: str | None, allowed: set[str], in_lambda=False):
            if formula is None:
                return
            expr = parse_formula(
                formula,
                time_symbols=() if in_lambda else self.time_symbols,
                avogadro_symbol=None if in_lambda else self.avogadro_symbol,
                component_ids=allowed | (set() if in_lambda else math_ids),
                function_ids=fdefs.keys(),
            )
            names, calls, csyms = formula_symbols(expr)
            bad = names - allowed - (set() if in_lambda else math_ids)
            if bad:
                rule = 20304 if in_lambda else 10215
                raise ValueError(
                    f"{where}: unknown symbol(s) {sorted(bad)} in '{formula}' (rule {rule})."
                )
            if in_lambda and csyms:
                raise ValueError(
                    f"{where}: csymbols {sorted(csyms)} are not allowed in a function "
                    "body; pass them as arguments (spec §4.3.2, rule 20304)."
                )
            for fname, n in calls.items():
                if fname not in fdefs:
                    raise ValueError(
                        f"{where}: call of undefined function '{fname}' (rule 10214)."
                    )
                if len(fdefs[fname].arguments) != n:
                    raise ValueError(
                        f"{where}: '{fname}' takes {len(fdefs[fname].arguments)} argument(s), "
                        f"got {n} (rule 10219)."
                    )
            for u in units_in_formula(expr):
                if u not in known_units:
                    raise ValueError(f"{where}: unknown unit '{u}' in units() (rule 10221).")
            if "rateOf" in csyms:
                import sympy as sp
                from sbmlmath.cfunction import CFunction  # noqa: F401

                for node in sp.preorder_traversal(expr):
                    if isinstance(node, sp.core.function.AppliedUndef) and getattr(
                        node.func, "definition_url", ""
                    ).endswith("rateOf"):
                        arg = node.args[0] if node.args else None
                        if not isinstance(arg, sp.Symbol):
                            raise ValueError(
                                f"{where}: rateOf() needs a single identifier (rule 10223)."
                            )
                        if arg.name in {r.variable for r in self.assignment_rules}:
                            raise ValueError(
                                f"{where}: rateOf({arg.name}) targets an assignment-rule "
                                "variable (rule 10224)."
                            )
                        self._check_rate_of_target(where, arg.name)

        for where, formula, extra in self.iter_formulas():
            check(where, formula, extra)
        for f in self.function_definitions:
            check(f"function '{f.id}'", f.formula, set(f.arguments), in_lambda=True)
        self._check_recursion()
        del assigned

    def algebraic_variables(self) -> set[str]:
        """Variables the algebraic rules determine: the Appendix B matching (p. 175) of the
        model's equations, with the algebraic rules matched last."""
        from .validators.structure import matching

        variables = {c.id for c in self.compartments if not c.constant}
        variables |= {s.id for s in self.species if not s.constant}
        variables |= {p.id for p in self.parameters if not p.constant}
        variables |= set(self.implicit_parameter_ids())
        for r in self.reactions:
            variables.add(r.id)
            variables |= {sr.id for sr in (*r.reactants, *r.products) if sr.id and not sr.constant}
        equations: list[tuple[str, set[str]]] = []
        for r in self.reactions:
            if r.kinetic_law is not None:
                for sr in (*r.reactants, *r.products):
                    s = next((x for x in self.species if x.id == sr.species), None)
                    if s is not None and not s.boundary_condition and not s.constant:
                        equations.append((f"species {s.id}", {s.id}))
                equations.append((f"kinetic law {r.id}", {r.id} & variables))
        for rule in (*self.assignment_rules, *self.rate_rules):
            equations.append((f"rule {rule.variable}", {rule.variable} & variables))
        first_algebraic = len(equations)
        ident = re.compile(r"[A-Za-z_]\w*")
        for i, ar in enumerate(self.algebraic_rules):
            if ar.formula:
                equations.append((f"algebraic {i}", set(ident.findall(ar.formula)) & variables))
        _, owner = matching(equations)
        return {v for v, eq in owner.items() if eq >= first_algebraic}

    def _check_rate_of_target(self, where: str, target: str) -> None:
        """Rules 10224 and 10225 (spec §3.4.6 p. 26)."""
        algebraic = self.algebraic_variables() if self.algebraic_rules else set()
        if target in algebraic:
            raise ValueError(
                f"{where}: rateOf({target}) targets a variable determined by an algebraic "
                "rule (rule 10224)."
            )
        sp_ = next((s for s in self.species if s.id == target), None)
        if sp_ is not None and not sp_.has_only_substance_units:
            assigned = {r.variable for r in self.assignment_rules}
            if sp_.compartment in assigned | algebraic:
                raise ValueError(
                    f"{where}: rateOf({target}) of a concentration species whose compartment "
                    f"'{sp_.compartment}' is set by an assignment or algebraic rule (rule 10225)."
                )

    def _check_recursion(self) -> None:
        """No (mutually) recursive FunctionDefinitions (rule 20303)."""
        from .converters.mathml_utils import formula_symbols, parse_formula

        fids = self.function_ids()
        graph: dict[str, set[str]] = {}
        for f in self.function_definitions:
            if f.formula is None:
                graph[f.id] = set()
                continue
            expr = parse_formula(
                f.formula, time_symbols=(), avogadro_symbol=None,
                component_ids=set(f.arguments), function_ids=fids,
            )
            graph[f.id] = set(formula_symbols(expr)[1])
        state: dict[str, int] = {}

        def visit(n: str, path: list[str]) -> None:
            state[n] = 1
            for m in graph.get(n, ()):
                if state.get(m) == 1:
                    raise ValueError(
                        "Recursive function definitions are not allowed: "
                        + " -> ".join(path + [m]) + " (rule 20303)."
                    )
                if state.get(m) is None:
                    visit(m, path + [m])
            state[n] = 2

        for f in graph:
            if state.get(f) is None:
                visit(f, [f])

    # ------------------------------------------------------------------
    # Convenience look-ups
    # ------------------------------------------------------------------

    def get_species_ids(self) -> list[str]:
        return [s.id for s in self.species]

    def get_parameter_ids(self) -> list[str]:
        return [p.id for p in self.parameters]

    def get_compartment_ids(self) -> list[str]:
        return [c.id for c in self.compartments]

    # ------------------------------------------------------------------
    # Serialisation helpers
    # ------------------------------------------------------------------

    def to_json(self) -> str:
        """Serialise the model to a JSON string."""
        return self.model_dump_json(indent=2, exclude_defaults=False)

    @classmethod
    def from_json(cls, json_str: str) -> ODEModel:
        """Deserialise a model from a JSON string (0.1.x JSON is accepted)."""
        return cls.model_validate_json(json_str)


def _warn(msg: str) -> None:  # pragma: no cover - helper for parsers
    warnings.warn(msg, UserWarning, stacklevel=3)
