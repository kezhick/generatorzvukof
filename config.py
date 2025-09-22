import json

class ConfigManager:
    def __init__(self, path='config.json'):
        self.path = path
        self.settings = self.get_default_settings()

    def get_default_settings(self):
        return {
            'volume': 0.3,
            'effects_presets': {
                'echo': {'delay': 0.5},
                'reverb': {'room_size': 0.5},
                'distortion': {}
            },
            'theme': 'Dark'
        }

    def load_config(self):
        try:
            with open(self.path, 'r') as f:
                loaded = json.load(f)
                self.settings.update(loaded)
        except FileNotFoundError:
            pass
        except json.JSONDecodeError:
            pass  # Invalid JSON, keep defaults
        return self.settings

    def save_config(self):
        with open(self.path, 'w') as f:
            json.dump(self.settings, f, indent=4)