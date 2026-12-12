from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    database_url: str = "mongodb+srv://7meetpatel_db_user:6azPnu7M6v3D7DhW@cluster0.hnpkci3.mongodb.net"
    jwt_secret: str = "8f3c9a71d2e6b405a8c1f739e0b52d64c7a91f3e6b8052d4a9c7f1e638b5d20a"
    jwt_minutes: int = 60 * 24
    cors_origins: str = "https://ai-platform-onvb.vercel.app,http://localhost:5173"
    gemini_api_key: str = ""
    gemini_models: str = "gemini-2.5-flash"
    mistral_api_key: str = ""
    mistral_models: str = "mistral-small-latest"
    groq_api_key: str = ""
    groq_models: str = "llama-3.3-70b-versatile"
    storage_dir: str = "storage"
    max_upload_mb: int = 20
    max_pages: int = 300
    embedding_model: str = "gemini-embedding-001"
    embedding_dim: int = 768
    pollinations_api_key: str = ""
    pollinations_image_models: str = "flux"
    cloudflare_account_id: str = ""
    cloudflare_api_token: str = ""
    cloudflare_image_models: str = "@cf/black-forest-labs/flux-1-schnell"
    max_images_per_day: int = 40
    tavily_api_key: str = ""
    rate_limit_per_minute: int = 120
    rate_limit_auth_per_minute: int = 10
    s3_bucket: str = ""
    s3_endpoint_url: str = ""
    s3_access_key_id: str = ""
    s3_secret_access_key: str = ""
    s3_region: str = "auto"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "Atlas <no-reply@localhost>"
    frontend_url: str = "http://localhost:5173"
    require_email_verification: bool = False
    auto_create_tables: bool = False  # dev shortcut; production uses `alembic upgrade head`
    model_config = {"env_file": ".env", "extra": "ignore"}

settings = Settings()
