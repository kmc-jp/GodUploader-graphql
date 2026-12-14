import os
import re
from typing import List

VARIABLE_PATTERN = re.compile(r"[a-z][0-9a-z_]*")


def _bool_from_env_var(from_env_var: str) -> bool:
    lowered = from_env_var.lower()
    if lowered == "true":
        return True

    if lowered.isdigit() and bool(int(lowered)):
        return True

    return False


def _create_property(env_var_name, default_value, var_type="str"):
    def getter(self):
        if var_type == "bool":
            return _bool_from_env_var(os.environ.get(env_var_name, ""))
        elif var_type == "int":
            return int(os.environ.get(env_var_name, default_value))
        else:
            return os.environ.get(env_var_name, default_value)

    def setter(self, new_value):
        if isinstance(new_value, bool):
            os.environ[env_var_name] = "1" if new_value else None
        else:
            os.environ[env_var_name] = str(new_value)

    return property(getter, setter)


class ConfigFromEnvironmentVariableMeta(type):
    def __new__(cls, classname, bases, dic):
        variables: List[str] = [k for k in dic if VARIABLE_PATTERN.match(k)]
        new_dic = {k: v for k, v in dic.items() if k.startswith("__")}

        for variable in variables:
            default_value = dic[variable]
            if callable(default_value):
                new_dic[variable] = default_value
                continue

            env_var_name = variable.upper()
            var_type = type(default_value).__name__

            new_dic[variable] = _create_property(env_var_name, default_value, var_type)

        return type.__new__(cls, classname, bases, new_dic)


class ConfigFromEnvironmentVariable(metaclass=ConfigFromEnvironmentVariableMeta):
    pass


class AppConfig(ConfigFromEnvironmentVariable):
    base_url = "http://localhost:3000/"
    debug = False
    db_url = ""
    db_echo = False
    gyazo_access_token = ""
    gyazo_api_url = "https://api.gyazo.com"
    gyazo_upload_url = "https://upload.gyazo.com"
    public_folder = os.path.join(os.path.dirname(__file__), "../../public")
    slack_token = ""
    slack_api_base_url = "https://www.slack.com/api/"

    twitter_consumer_key = ""
    twitter_consumer_secret = ""
    twitter_access_token = ""
    twitter_access_token_secret = ""
    twitter_api_host = "api.twitter.com"
    twitter_upload_host = "upload.twitter.com"

    testing = False


app_config = AppConfig()
