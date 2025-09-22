import numpy as np
from numpy import linspace, sin, pi, sign, clip
from kivymd.app import MDApp
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.gridlayout import MDGridLayout
from kivymd.uix.button import MDButton, MDIconButton
from kivymd.uix.label import MDLabel
from kivymd.uix.slider import MDSlider
from kivymd.uix.card import MDCard
from kivymd.uix.appbar import MDTopAppBar
from kivymd.uix.navigationdrawer import MDNavigationDrawer
from kivymd.uix.screen import MDScreen
from kivymd.uix.screenmanager import MDScreenManager
from kivymd.uix.selectioncontrol import MDSwitch
from kivymd.uix.menu import MDDropdownMenu
from kivymd.theming import ThemableBehavior
from piano_roll import PianoRoll
from kivy.animation import Animation
from kivy.core.window import Window
from kivy.uix.scrollview import ScrollView
import pygame
import pyaudio
from pydub import AudioSegment
from pydub.effects import normalize
import wave
import threading
import time
from pydub.generators import Sine
from kivy.clock import Clock

from config import ConfigManager

def generate_tone(frequency, duration=0.5, waveform='sine'):
    sample_rate = 44100
    t = linspace(0, duration, int(sample_rate * duration), False)
    
    if waveform == 'sine':
        wave = sin(2 * pi * frequency * t)
    elif waveform == 'square':
        wave = sign(sin(2 * pi * frequency * t))
    elif waveform == 'sawtooth':
        # Sawtooth: rising from -1 to 1
        wave = 2 * (t * frequency % 1) - 1
    else:
        wave = sin(2 * pi * frequency * t)  # default to sine
    
    wave = wave * (2**15 - 1)
    wave = clip(wave, -(2**15), 2**15 - 1).astype(np.int16)
    wave = np.column_stack((wave, wave))
    return wave

class AnimatedMDButton(MDButton):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.original_height = self.height
        self.hovered = False
        self.opacity = 0
        anim = Animation(opacity=1, duration=0.5)
        anim.start(self)

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            press_anim = Animation(
                height=self.original_height * 1.1,
                duration=0.1
            )
            press_anim.start(self)
            Clock.schedule_once(self.revert_press, 0.2)
        return super().on_touch_down(touch)

    def revert_press(self, dt):
        revert_anim = Animation(
            height=self.original_height,
            duration=0.1
        )
        revert_anim.start(self)

    def check_hover(self, pos):
        collide = self.collide_point(*pos)
        if collide and not self.hovered:
            self.hovered = True
            hover_anim = Animation(
                height=self.original_height * 1.05,
                opacity=0.8,
                duration=0.1
            )
            hover_anim.start(self)
        elif not collide and self.hovered:
            self.hovered = False
            leave_anim = Animation(
                height=self.original_height,
                opacity=1.0,
                duration=0.1
            )
            leave_anim.start(self)


class AnimatedToggleButton(AnimatedMDButton):  # Custom toggle using MD button state
    def __init__(self, text='OFF', **kwargs):
        super().__init__(text=text, **kwargs)
        self.state = 'normal'
        self.original_height = self.height
        self.hovered = False
        self.opacity = 0
        anim = Animation(opacity=1, duration=0.5)
        anim.start(self)
        self.bind(on_release=self.toggle_state)

    def toggle_state(self, instance):
        self.state = 'down' if self.state == 'normal' else 'normal'
        self.text = self.text.replace('ON', 'OFF').replace('OFF', 'ON') if 'Loop' in self.text else self.text
        # Add visual toggle, e.g., change md_bg_color

class NoteWidget(MDBoxLayout):
    def __init__(self, freq, note_name, app, **kwargs):
        super().__init__(orientation='vertical', spacing=10, padding=10, adaptive_height=True, **kwargs)
        self.freq = freq
        self.note_name = note_name
        self.app = app
        self.loop_active = False
        self.sound = None
        
        self.add_widget(MDLabel(text=note_name, theme_text_color="Primary", size_hint_y=None, height=30))
        
        play_btn = AnimatedMDButton(text='Play', icon="play", size_hint_y=None, height=40)
        play_btn.bind(on_release=self.play_tone)
        self.add_widget(play_btn)
        
        self.loop_toggle = AnimatedToggleButton(text='Loop OFF', size_hint_y=None, height=40)
        self.loop_toggle.bind(on_release=self.toggle_loop)
        self.add_widget(self.loop_toggle)
        
        self.waveform_text = 'sine'
        waveform_btn = MDButton(text='sine', size_hint_y=None, height=40)
        self.waveform_menu = MDDropdownMenu(
            caller=waveform_btn,
            items=[{"text": w, "viewclass": "MDButton", "on_release": lambda x=w: self.set_waveform(x)} for w in ('sine', 'square', 'sawtooth')],
            width_mult=4
        )
        waveform_btn.bind(on_release=self.waveform_menu.open)
        self.add_widget(waveform_btn)
    
    def set_waveform(self, waveform):
        self.waveform_text = waveform
        self.waveform_menu.caller.text = waveform
        self.waveform_menu.dismiss()
    
    def play_tone(self, instance):
        if self.sound:
            self.sound.stop()
        
        waveform = self.waveform_text
        audio_data = generate_tone(self.freq, waveform=waveform)
        
        self.sound = pygame.mixer.Sound(array=audio_data)
        self.sound.set_volume(self.app.volume)
        
        loops = -1 if self.loop_active else 1
        self.sound.play(loops=loops)
    
    def toggle_loop(self, instance):
        self.loop_active = not self.loop_active
        self.loop_toggle.text = 'Loop ON' if self.loop_active else 'Loop OFF'
        
        if self.sound:
            self.sound.stop()
            if self.loop_active:
                # Re-generate and play with loop
                waveform = self.waveform_text
                audio_data = generate_tone(self.freq, waveform=waveform)
                self.sound = pygame.mixer.Sound(array=audio_data)
                self.sound.set_volume(self.app.volume)
                self.sound.play(loops=-1)
    
    def stop_tone(self):
        if self.sound:
            self.sound.stop()
            self.sound = None

class SoundGeneratorApp(MDApp):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.config = ConfigManager()
        self.config.load_config()

    def build(self):
        self.theme_cls.theme_style = self.config.settings['theme']  # From config
        self.theme_cls.primary_palette = "Blue"
        
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
        
        self.volume = self.config.settings['volume']
        self.recording = False
        self.audio_frames = []
        self.temp_file = None
        self.note_widgets = []
        
        # Screen Manager
        self.screen_manager = MDScreenManager()
        main_screen = MDScreen(name='main')
        
        # Scaffold for layout
        scaffold = MDBoxLayout(orientation='vertical', spacing=10, padding=10)
        
        # Toolbar
        toolbar = MDTopAppBar(
            title="GeneratorZvukof",
            elevation=10
        )
        toolbar.right_action_items = [['dots-vertical', lambda x: self.toggle_nav_drawer()]]
        scaffold.add_widget(toolbar)
        
        # Navigation Drawer for sidebar
        self.nav_drawer = MDNavigationDrawer()
        sidebar_content = MDBoxLayout(orientation='vertical', padding=10, spacing=10, size_hint_y=None, height=400)
        
        # Theme switch
        theme_switch = MDSwitch(
            active=(self.theme_cls.theme_style == "Dark"),
            size_hint_x=0.8,
            pos_hint={'center_x': 0.5}
        )
        theme_switch.bind(active=self.switch_theme)
        sidebar_content.add_widget(MDLabel(text='Dark Theme', size_hint_y=None, height=30))
        sidebar_content.add_widget(theme_switch)
        
        # Volume in sidebar
        sidebar_content.add_widget(MDLabel(text='Volume', size_hint_y=None, height=30))
        self.volume_slider = MDSlider(min=0, max=1, value=self.volume, size_hint_y=None, height=50)
        self.volume_slider.bind(value=self.on_volume_change)
        sidebar_content.add_widget(self.volume_slider)
        
        # Effects dropdown in sidebar
        self.effect_text = 'none'
        effect_btn = MDButton(text='none', size_hint_y=None, height=40)
        self.effect_menu = MDDropdownMenu(
            caller=effect_btn,
            items=[{"text": e, "viewclass": "MDButton", "on_release": lambda x=e: self.set_effect(x)} for e in ('none', 'echo', 'reverb', 'distortion')],
            width_mult=4
        )
        effect_btn.bind(on_release=self.effect_menu.open)
        sidebar_content.add_widget(MDLabel(text='Effect', size_hint_y=None, height=30))
        sidebar_content.add_widget(effect_btn)
        
        self.nav_drawer.add_widget(sidebar_content)
        
        # Main content
        main_content = MDBoxLayout(orientation='vertical', spacing=10, padding=10)
        
        # Notes grid in MDCard
        notes_card = MDCard(size_hint_y=None, height=300, padding=10, radius=[10])
        notes_layout = MDGridLayout(cols=2, spacing=10, adaptive_height=True)
        notes = [
            (261.63, 'C5'),
            (329.63, 'D5'),
            (392.00, 'E5'),
            (440.00, 'A5')
        ]
        for freq, name in notes:
            note_widget = NoteWidget(freq, name, app=self)
            self.note_widgets.append(note_widget)
            notes_layout.add_widget(note_widget)
        notes_card.add_widget(notes_layout)
        main_content.add_widget(notes_card)
        
        # Piano Roll - wrap in ScrollView for responsiveness
        scroll = ScrollView(size_hint=(1, None), height=400, do_scroll_x=False, do_scroll_y=True)
        self.piano_roll = PianoRoll(app=self)
        scroll.add_widget(self.piano_roll)
        main_content.add_widget(scroll)
        
        # Sequence controls in MDCard
        seq_card = MDCard(size_hint_y=None, height=80, padding=10, radius=[10])
        seq_layout = MDBoxLayout(orientation='horizontal', spacing=10, adaptive_height=True)
        play_seq_btn = AnimatedMDButton(text='Play Sequence', icon="play", size_hint_x=None, width=120)
        play_seq_btn.bind(on_release=self.play_sequence)
        seq_layout.add_widget(play_seq_btn)
        seq_card.add_widget(seq_layout)
        main_content.add_widget(seq_card)
        
        # Buttons row
        buttons_layout = MDBoxLayout(orientation='horizontal', spacing=10, size_hint_y=None, height=50)
        record_btn = AnimatedMDButton(text='Record', icon="microphone", size_hint_x=0.3)
        record_btn.bind(on_release=self.start_recording)
        buttons_layout.add_widget(record_btn)
        
        render_btn = AnimatedMDButton(text='Render', icon="export", size_hint_x=0.3)
        render_btn.bind(on_release=self.render_audio)
        buttons_layout.add_widget(render_btn)
        
        stop_btn = AnimatedMDButton(text='Stop All', icon="stop", size_hint_x=0.3)
        stop_btn.bind(on_release=self.stop_all)
        buttons_layout.add_widget(stop_btn)
        main_content.add_widget(buttons_layout)
        
        scaffold.add_widget(main_content)
        main_screen.add_widget(scaffold)
        main_screen.add_widget(self.nav_drawer)  # Add drawer to screen
        self.screen_manager.add_widget(main_screen)
        
        # Bind mouse for hover
        Window.bind(mouse_pos=self.on_mouse_pos)
        
        return self.screen_manager
    
    def set_effect(self, effect):
        self.effect_text = effect
        self.effect_menu.caller.text = effect
        self.effect_menu.dismiss()
    
    def toggle_nav_drawer(self):
        self.nav_drawer.set_state("open")
    
    def switch_theme(self, instance, value):
        self.theme_cls.theme_style = "Dark" if value else "Light"
    
    def on_mouse_pos(self, window, pos):
        # Apply hover to animated buttons - walk through root
        if hasattr(self.root, 'walk'):
            for widget in self.root.walk(restrict=True):
                if isinstance(widget, (AnimatedMDButton, AnimatedToggleButton)):
                    widget.check_hover(pos)
    
    def on_volume_change(self, instance, value):
        self.volume = value
        for widget in self.note_widgets:
            if widget.sound:
                widget.sound.set_volume(value)
    
    def stop_all(self, instance):
        for widget in self.note_widgets:
            widget.stop_tone()
    
    def play_sequence(self, instance):
        effect = self.effect_text
        self.piano_roll.play_sequence(effect)
    
    def start_recording(self, instance):
        if self.recording:
            return
        self.recording = True
        self.audio_frames = []
        self.p = pyaudio.PyAudio()
        self.sample_width = self.p.get_sample_size(pyaudio.paInt16)
        self.stream = self.p.open(format=pyaudio.paInt16,
                                  channels=2,
                                  rate=44100,
                                  input=True,
                                  frames_per_buffer=1024,
                                  stream_callback=self.audio_callback)
        self.stream.start_stream()
        # Auto-stop after 10 seconds
        threading.Timer(10.0, self.stop_recording).start()
    
    def audio_callback(self, in_data, frame_count, time_info, status):
        self.audio_frames.append(in_data)
        return (in_data, pyaudio.paContinue)
    
    def stop_recording(self):
        if not self.recording:
            return
        self.stream.stop_stream()
        self.stream.close()
        self.p.terminate()
        # Save to temp.wav
        self.temp_file = 'temp.wav'
        wf = wave.open(self.temp_file, 'wb')
        wf.setnchannels(2)
        wf.setsampwidth(self.sample_width)
        wf.setframerate(44100)
        wf.writeframes(b''.join(self.audio_frames))
        wf.close()
        self.recording = False
    
    def render_audio(self, instance):
        if not self.temp_file:
            return
        try:
            audio = AudioSegment.from_wav(self.temp_file)
            normalized_audio = normalize(audio)
            output_file = 'output.wav'
            normalized_audio.export(output_file, format='wav')
            # Play with volume
            pygame.mixer.music.load(output_file)
            pygame.mixer.music.set_volume(self.volume)
            pygame.mixer.music.play()
        except Exception as e:
            print(f"Error in render: {e}")
    
    def play_tone(self, frequency, waveform='sine'):
        audio_data = generate_tone(frequency, waveform=waveform)
        sound = pygame.mixer.Sound(array=audio_data)
        sound.set_volume(self.volume)
        sound.play()

    def on_stop(self):
        self.config.settings['volume'] = self.volume
        self.config.settings['theme'] = self.theme_cls.theme_style
        self.config.save_config()
        super().on_stop()

if __name__ == '__main__':
    SoundGeneratorApp().run()
