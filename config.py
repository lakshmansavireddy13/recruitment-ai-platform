import os
from urllib.parse import quote_plus
from dotenv import load_dotenv

load_dotenv()


def build_db_uri():
    """Builds the MySQL connection string from Railway/cloud URLs or DB_* env vars."""
    url = (
        os.environ.get("MYSQL_URL")
        or os.environ.get("DATABASE_URL")
        or os.environ.get("MYSQL_PUBLIC_URL")
        or ""
    ).strip()
    if url:
        if url.startswith("mysql://"):
            return "mysql+pymysql://" + url[len("mysql://"):]
        return url

    user = os.environ.get("DB_USER") or os.environ.get("MYSQLUSER", "")
    raw_password = os.environ.get("DB_PASSWORD") or os.environ.get("MYSQLPASSWORD", "")
    password = quote_plus(raw_password)
    host = os.environ.get("DB_HOST") or os.environ.get("MYSQLHOST", "localhost")
    port = os.environ.get("DB_PORT") or os.environ.get("MYSQLPORT", "3306")
    name = os.environ.get("DB_NAME") or os.environ.get("MYSQLDATABASE", "")
    return f"mysql+pymysql://{user}:{password}@{host}:{port}/{name}"


class Config:
    """Base settings shared by every environment."""
    SECRET_KEY = os.environ.get("SECRET_KEY")
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB upload limit
    UPLOAD_FOLDER = os.path.join(os.path.abspath(os.path.dirname(__file__)), "uploads")

    SQLALCHEMY_DATABASE_URI = build_db_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,   # test a connection before using it
        "pool_recycle": 280,     # refresh connections before MySQL closes them
    }


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False
    SESSION_COOKIE_HTTPONLY = True   # JavaScript cannot read the session cookie
    SESSION_COOKIE_SAMESITE = "Lax"  # browser won't send it on cross-site POSTs


config_by_name = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
}
