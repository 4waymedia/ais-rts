import os

# Pattern 1: os.getenv
env_var = os.getenv("DATABASE_URL")

# Pattern 2: os.environ.get
api_key = os.environ.get("API_KEY")

# Pattern 3: os.environ subscript (mutation)
os.environ["DEBUG_MODE"] = "True"

# Pattern 4: settings.get
settings = {"DEBUG": True}
debug_val = settings.get("DEBUG")

# Pattern 5: config subscript
config = {"PORT": 8080}
port = config["PORT"]

# Pattern 6: config attribute
class Config:
    SECRET_KEY = "super-secret"

cfg = Config()
secret = cfg.SECRET_KEY

# Pattern 7: loader.get_config
class MyLoader:
    def get_config(self, path):
        return {}

loader = MyLoader()
conf = loader.get_config("app_config.json")

# Pattern 8: ConfigLoader().get_db_config()
class ConfigLoader:
    def get_db_config(self):
        return {}

db_conf = ConfigLoader().get_db_config()
