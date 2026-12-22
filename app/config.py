from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ollama_base_url: str = "http://localhost:11434"
    vlm_model: str = "gemma4:12b-it-qat"
    vlm_think: bool | None = False
    ollama_keep_alive: str = "15m"
    vlm_timeout_seconds: float = 120.0

    max_image_width: int = 840
    jpeg_quality: int = 85

    current_jalali_year: int = 1405
    max_discount_percent: int = 70
    discount_step_percent: int = 5


settings = Settings()
