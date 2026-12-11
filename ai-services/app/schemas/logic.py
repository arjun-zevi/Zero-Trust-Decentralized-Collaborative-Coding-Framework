from pydantic import BaseModel


class LogicAbstractionRequest(BaseModel):
    code: str
    language: str


class LogicAbstractionResponse(BaseModel):
    abstracted_code: str
    mapping: dict
    functions: list[str]
    variables: list[str]


class LogicReconstructionRequest(BaseModel):
    code: str
    language: str
    mapping: dict


class LogicReconstructionResponse(BaseModel):
    reconstructed_code: str
