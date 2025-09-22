import numpy as np
from numpy import linspace, sin, pi, sign, clip
from kivy.app import App
from piano_roll import PianoRoll
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.button import Button
from kivy.uix.togglebutton import ToggleButton
from kivy.uix.spinner import Spinner
from kivy.uix.label import Label
from kivy.uix.slider import Slider
from kivy.animation import Animation
import pygame
import pyaudio
from pydub import AudioSegment
from pydub.effects import normalize
import wave
import threading
import time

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

class NoteWidget(BoxLayout):
    def __init__(self, freq, note_name, app, **kwargs):
        super().__init__(orientation='vertical', spacing=30, padding=15, **kwargs)
        self.freq = freq
        self.note_name = note_name
        self.app = app
        self.loop_active = False
        self.sound = None
        
        self.add_widget(Label(text=note_name, size_hint_y=None, height=30))
        
        play_btn = Button(text='Play ' + note_name, size_hint_y=None, height=40)
        play_btn.bind(on_press=self.play_tone)
        play_btn.original_height = play_btn.height
        play_btn.bind(on_press=lambda instance: Animation(height=instance.original_height * 1.1, duration=0.1).start(instance))
        play_btn.bind(on_release=lambda instance: Animation(height=instance.original_height, duration=0.1).start(instance))
        self.add_widget(play_btn)
        
        self.loop_toggle = ToggleButton(text='Loop OFF', size_hint_y=None, height=40)
        self.loop_toggle.bind(on_state=self.toggle_loop)
        self.loop_toggle.original_height = self.loop_toggle.height
        self.loop_toggle.bind(on_press=lambda instance: Animation(height=instance.original_height * 1.1, duration=0.1).start(instance))
        self.loop_toggle.bind(on_release=lambda instance: Animation(height=instance.original_height, duration=0.1).start(instance))
        self.add_widget(self.loop_toggle)
        
        self.waveform_spinner = Spinner(
            text='sine',
            values=('sine', 'square', 'sawtooth'),
            size_hint_y=None,
            height=40
        )
        self.add_widget(self.waveform_spinner)
    
    def play_tone(self, instance):
        if self.sound:
            self.sound.stop()
        
        waveform = self.waveform_spinner.text
        audio_data = generate_tone(self.freq, waveform=waveform)
        
        self.sound = pygame.mixer.Sound(array=audio_data)
        self.sound.set_volume(self.app.volume)
        
        loops = -1 if self.loop_active else 1
        self.sound.play(loops=loops)
    
    def toggle_loop(self, instance, value):
        self.loop_active = (value == 'down')
        self.loop_toggle.text = 'Loop ON' if self.loop_active else 'Loop OFF'
        
        if self.sound:
            self.sound.stop()
            if self.loop_active:
                # Re-generate and play with loop
                waveform = self.waveform_spinner.text
                audio_data = generate_tone(self.freq, waveform=waveform)
                self.sound = pygame.mixer.Sound(array=audio_data)
                self.sound.set_volume(self.app.volume)
                self.sound.play(loops=-1)
    
    def stop_tone(self):
        if self.sound:
            self.sound.stop()
            self.sound = None

class SoundGeneratorApp(App):
    def build(self):
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
        
        self.volume = 0.3
        self.recording = False
        self.audio_frames = []
        self.temp_file = None
        main_layout = BoxLayout(orientation='vertical', padding=20, spacing=30)
        self.note_widgets = []
        
        notes = [
            (261.63, 'C5'),
            (329.63, 'D5'),
            (392.00, 'E5'),
            (440.00, 'A5')
        ]
        
        notes_layout = GridLayout(cols=2, spacing=30, padding=20)
        for freq, name in notes:
            note_widget = NoteWidget(freq, name, app=self)
            self.note_widgets.append(note_widget)
            notes_layout.add_widget(note_widget)
        main_layout.add_widget(notes_layout)

        piano_roll = PianoRoll(app=self)
        main_layout.add_widget(piano_roll)

        record_btn = Button(text='Record', size_hint_y=None, height=50)
        record_btn.original_height = record_btn.height
        record_btn.bind(on_press=lambda instance: Animation(height=instance.original_height * 1.1, duration=0.1).start(instance))
        record_btn.bind(on_release=lambda instance: Animation(height=instance.original_height, duration=0.1).start(instance))
        record_btn.bind(on_press=self.start_recording)
        main_layout.add_widget(record_btn)

        render_btn = Button(text='Render', size_hint_y=None, height=50)
        render_btn.original_height = render_btn.height
        render_btn.bind(on_press=lambda instance: Animation(height=instance.original_height * 1.1, duration=0.1).start(instance))
        render_btn.bind(on_release=lambda instance: Animation(height=instance.original_height, duration=0.1).start(instance))
        render_btn.bind(on_press=self.render_audio)
        main_layout.add_widget(render_btn)
        
        stop_all_btn = Button(text='Stop All', size_hint_y=None, height=50)
        stop_all_btn.original_height = stop_all_btn.height
        stop_all_btn.bind(on_press=lambda instance: Animation(height=instance.original_height * 1.1, duration=0.1).start(instance))
        stop_all_btn.bind(on_release=lambda instance: Animation(height=instance.original_height, duration=0.1).start(instance))
        stop_all_btn.bind(on_press=self.stop_all)
        main_layout.add_widget(stop_all_btn)
        
        volume_label = Label(text='Volume', size_hint_y=None, height=30)
        main_layout.add_widget(volume_label)
        
        volume_slider = Slider(min=0, max=1, value=0.3, size_hint_y=None, height=50)
        volume_slider.bind(value=self.on_volume_change)
        main_layout.add_widget(volume_slider)
        
        return main_layout
    
    def on_volume_change(self, instance, value):
        self.volume = value
        for widget in self.note_widgets:
            if widget.sound:
                widget.sound.set_volume(value)
    
    def stop_all(self, instance):
        for widget in self.note_widgets:
            widget.stop_tone()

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

if __name__ == '__main__':
    SoundGeneratorApp().run()
