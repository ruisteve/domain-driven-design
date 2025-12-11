import os

def get_postgres_uri():
    host = os.environ.get("POSTGRES_HOST", "localhost")
    port = 5432
    password = os.environ.get("POSTGRES_PASSWORD", "password")
    user = os.environ.get("POSTGRES_USER", "user")
    db_name = os.environ.get("POSTGRES_DB", "allocations")
    return f"postgresql://{user}:{password}@{host}:{port}/{db_name}"

def get_api_url():
    host = os.environ.get("API_HOST", "localhost")
    port = os.environ.get("API_PORT", 8000)
    return f"http://{host}:{port}"

def get_redis_host_and_port():
    host = os.environ.get("REDIS_HOST", "localhost")
    port = os.environ.get("REDIS_PORT", 6379)
    return dict(host=host, port=port)