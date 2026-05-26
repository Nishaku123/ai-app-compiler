from pydantic import BaseModel, Field


class Entity(BaseModel):
    name:       str
    fields:     list[str] = Field(min_length=1)
    relations:  list[str] = Field(default_factory=list)


class Permission(BaseModel):
    role:     str
    actions:  list[str] = Field(min_length=1)  # e.g. ["read", "create"]
    resource: str


class Page(BaseModel):
    name:       str
    route:      str                              # e.g. "/dashboard"
    roles:      list[str] = Field(min_length=1) # which roles can access
    components: list[str] = Field(default_factory=list)


class BusinessFlow(BaseModel):
    name:   str                                  # e.g. "User Registration"
    steps:  list[str] = Field(min_length=2)      # ordered action list


class DesignOutput(BaseModel):
    """Stage 2 output contract — consumed by Stages 3-6."""
    run_id:           str
    entities:         list[Entity]       = Field(min_length=1)
    user_roles:       list[str]          = Field(min_length=1)
    permissions:      list[Permission]   = Field(min_length=1)
    app_pages:        list[Page]         = Field(min_length=1)
    navigation_flow:  list[str]          = Field(min_length=1)  # ordered page names
    business_flows:   list[BusinessFlow] = Field(min_length=1)