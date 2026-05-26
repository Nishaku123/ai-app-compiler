from pydantic import BaseModel


class SimulationStep(BaseModel):
    action:   str           # e.g. "POST /api/auth/login"
    actor:    str           # role performing the action
    input:    dict          # request payload summary
    output:   dict          # response summary
    status:   int           # HTTP status code


class Simulation(BaseModel):
    scenario: str
    steps:    list[SimulationStep]
    success:  bool
    reason:   str = ""      # populated on failure


class SimulationSummary(BaseModel):
    total:   int
    success: int
    failed:  int


class SimulationOutput(BaseModel):
    """Stage 6 output contract."""
    run_id:      str
    simulations: list[Simulation]
    summary:     SimulationSummary