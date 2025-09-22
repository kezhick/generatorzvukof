import numpy as np
from numpy import linspace, sin, pi, sign, clip
from kivy.uix.widget import Widget
from kivy.graphics import Color, Line, Rectangle
from kivy.clock import Clock
from kivymd.uix.slider import MDSlider
import pygame
# from pydub import AudioSegment
# from pydub.effects import normalize
import io

class PianoRoll(Widget):
    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.size_hint_y = None
        self.height = 400
        self.notes = []
        self.pitches = self._generate_pitches()
        self.px_per_sec = 50
        self.max_time = 10
        self.row_height = self.height / len(self.pitches)
        self.shift = 0
        self.grabbed_note = None
        self.resize_mode = False
        self.grab_offset_x = 0
        self.bind(size=self._update_graphics)
        Clock.schedule_once(self.draw_grid, 0)

        # Octave shift slider
        self.shift_slider = MDSlider(min=-12, max=12, value=0, step=1, orientation='horizontal', size_hint_y=None, height=50)
        self.shift_slider.bind(value=self.on_shift_change)
        self.add_widget(self.shift_slider)

    def _generate_pitches(self):
        pitches = []
        a0 = 27.5
        for i in range(88):
            pitches.append(a0 * (2 ** (i / 12.0)))
        return pitches

    def on_shift_change(self, instance, value):
        self.shift = int(value)

    def _update_graphics(self, *args):
        self.row_height = self.height / len(self.pitches)
        self.draw_grid()

    def draw_grid(self, dt=0):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(0.5, 0.5, 0.5, 1)  # gray
            # Vertical lines for time
            for t in range(self.max_time + 1):
                x = t * self.px_per_sec
                Line(points=[x, 0, x, self.height], width=1)
            # Horizontal lines for octaves (every 12 semitones)
            for i in range(0, 88, 12):
                y = i * self.row_height
                Line(points=[0, y, self.width, y], width=2)
            # Lighter lines for semitones
            Color(0.7, 0.7, 0.7, 1)
            for i in range(1, 88, 1):
                if i % 12 != 0:
                    y = i * self.row_height
                    Line(points=[0, y, self.width, y], width=0.5)
        self.update_notes()

    def update_notes(self):
        self.canvas.clear()
        with self.canvas:
            for note in self.notes:
                # Color based on duration
                intensity = min(1.0, note['duration'] / 2.0)  # Green intensity up to 2 sec
                Color(0, intensity, 0, 1)
                x = note['start'] * self.px_per_sec
                y = note['pitch_index'] * self.row_height
                w = note['duration'] * self.px_per_sec
                h = self.row_height
                Rectangle(pos=(x, y), size=(w, h))

    def generate_simple_tone(self, frequency, duration=0.5):
        sample_rate = 44100
        t = linspace(0, duration, int(sample_rate * duration), False)
        wave = sin(2 * pi * frequency * t)
        wave = wave * (2**15 - 1)
        wave = clip(wave, -(2**15), 2**15 - 1).astype(np.int16)
        wave = np.column_stack((wave, wave))
        return wave

    def play_tone(self, frequency):
        self.app.play_tone(frequency)

    def play_sequence(self, effect):
        if not self.notes:
            return
        # Sort notes by start time
        sorted_notes = sorted(self.notes, key=lambda n: n['start'])
        total_duration = max(n['start'] + n['duration'] for n in sorted_notes)
        sample_rate = 44100
        # Create silent base
        # silent = AudioSegment.silent(duration=int(total_duration * 1000))
        # for note in sorted_notes:
        #     effective_pitch_index = min(max(note['pitch_index'] + self.shift, 0), len(self.pitches) - 1)
        #     freq = self.pitches[effective_pitch_index]
        #     audio_data = self.generate_simple_tone(freq, note['duration'])
        #     # Convert to AudioSegment
        #     audio_segment = AudioSegment(
        #         audio_data.tobytes(),
        #         frame_rate=sample_rate,
        #         sample_width=2,
        #         channels=2
        #     )
        #     start_ms = int(note['start'] * 1000)
        #     silent = silent.overlay(audio_segment, position=start_ms)
        # # Apply effect
        # if effect == 'echo':
        #     echo = silent.overlay(silent.shift(500))
        #     silent = echo
        # elif effect == 'reverb':
        #     reverb = silent
        #     for i in range(3):
        #         delay = 100 * (i + 1)
        #         echo_layer = silent.shift(delay).apply_gain(-10)
        #         reverb = reverb.overlay(echo_layer)
        #     silent = reverb
        # elif effect == 'distortion':
        #     silent = silent + 6  # Boost gain
        #     silent = silent.compress_dynamic_range()
        # # Normalize
        # silent = normalize(silent)
        # # Export to temp file
        # temp_path = 'seq_temp.wav'
        # silent.export(temp_path, format='wav')
        # # Play
        # sound = pygame.mixer.Sound(temp_path)
        # sound.set_volume(self.app.volume)
        # sound.play()
        print("Play sequence disabled due to pydub issue")

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos) or self.shift_slider.collide_point(*touch.pos):
            return False
        x, y = touch.pos
        time_pos = x / self.px_per_sec
        pitch_index = int(y / self.row_height)
        if pitch_index >= len(self.pitches) or pitch_index < 0:
            return False

        effective_pitch_index = min(max(pitch_index + self.shift, 0), len(self.pitches) - 1)
        pitch = self.pitches[effective_pitch_index]

        hit_note = None
        for note in self.notes:
            note_x = note['start'] * self.px_per_sec
            note_y = note['pitch_index'] * self.row_height
            note_w = note['duration'] * self.px_per_sec
            note_h = self.row_height
            if note_x <= x <= note_x + note_w and note_y <= y <= note_y + note_h:
                hit_note = note
                break

        if touch.button == 'right':
            if hit_note:
                self.notes.remove(hit_note)
                self.update_notes()
            return True
        elif touch.button == 'left':
            if hit_note:
                self.grabbed_note = hit_note
                self.resize_mode = (x > note_x + note_w * 0.8)
                if self.resize_mode:
                    end_x = note_x + note_w
                    self.grab_offset_x = x - end_x
                else:
                    self.grab_offset_x = x - note_x
                self.play_tone(pitch)
            else:
                duration = 0.5
                new_note = {'start': time_pos, 'duration': duration, 'pitch_index': pitch_index}
                self.notes.append(new_note)
                self.play_tone(pitch)
                self.update_notes()
            return True
        return False

    def on_touch_move(self, touch):
        if self.grabbed_note and self.collide_point(*touch.pos) and touch.button == 'left':
            x = touch.x
            if self.resize_mode:
                new_end_x = x - self.grab_offset_x
                new_duration = max(0.1, (new_end_x / self.px_per_sec - self.grabbed_note['start']))
                self.grabbed_note['duration'] = new_duration
            else:
                new_start_x = x - self.grab_offset_x
                delta_time = (new_start_x - (self.grabbed_note['start'] * self.px_per_sec)) / self.px_per_sec
                self.grabbed_note['start'] += delta_time
                self.grabbed_note['start'] = max(0, self.grabbed_note['start'])
            self.update_notes()
            return True
        return False

    def on_touch_up(self, touch):
        if touch.button == 'left':
            self.grabbed_note = None
            self.resize_mode = False
        return False