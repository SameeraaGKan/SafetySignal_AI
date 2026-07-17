from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o"
    DATABASE_URL: str = "postgresql+psycopg://safesignal:safesignal@localhost:5432/safesignal"
    REDIS_URL: str = "redis://localhost:6379/0"
    JWT_SECRET: str = "dev-secret-change-me"
    JWT_EXPIRE_MINUTES: int = 1440
    ENV: str = "development"
    CORS_ORIGINS: list[str] = ["http://localhost:5173"]


settings = Settings()
