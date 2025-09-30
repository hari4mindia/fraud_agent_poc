from pydantic import BaseModel, Field
from typing import Optional
import yaml, pathlib

class Thresholds(BaseModel):
    high: float = Field(0.90, ge=0.0, le=1.0)
    medium: float = Field(0.60, ge=0.0, le=1.0)

class SageMakerCfg(BaseModel):
    enabled: bool = False
    region: str = "eu-west-1"
    endpoint_name: str = "fraud-xgb-endpoint"
    timeout_secs: int = 5

class S3Cfg(BaseModel):
    enabled: bool = False
    bucket: str = "your-prefix-fraud-logs"
    prefix: str = "decisions"

class HFCfg(BaseModel):
    enabled: bool = False
    model_id: str = "google/flan-t5-small"
    max_new_tokens: int = 128
    temperature: float = 0.1

class DemoCfg(BaseModel):
    otp_mode: str = "prompt"  # prompt | yes | no
    what_if: bool = False

class Config(BaseModel):
    thresholds: Thresholds = Thresholds()
    sagemaker: SageMakerCfg = SageMakerCfg()
    s3: S3Cfg = S3Cfg()
    hf: HFCfg = HFCfg()
    demo: DemoCfg = DemoCfg()

def load_config(path: str = "config/config.yaml") -> Config:
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    cfg = Config(**data)
    # sanity: high must be >= medium
    assert cfg.thresholds.high >= cfg.thresholds.medium, "high must be >= medium"
    return cfg
