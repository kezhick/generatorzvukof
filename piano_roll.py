import numpy as np
from numpy import linspace, sin, pi, sign, clip
from kivy.uix.widget import Widget
from kivy.graphics import Color, Line, Rectangle
from kivy.clock import Clock
import pygame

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
        self.bind(size=self._update_graphics)
        Clock.schedule_once(self.draw_grid, 0)

    def _generate_pitches(self):
        pitches = []
        a0 = 27.5
        for i in range(88):
            pitches.append(a0 * (2 ** (i / 12.0)))
        return pitches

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
                Line(points=[0, y, self.width, y], width=1)
        self.update_notes()

    def update_notes(self):
        self.canvas.clear()
        with self.canvas:
            for note in self.notes:
                # Color based on duration (simple: green for all, can extend)
                Color(0, 1, 0, 1)  # green
                x = note['start'] * self.px_per_sec
                y = note['pitch_index'] * self.row_height
                w = note['duration'] * self.px_per_sec
                h = self.row_height
                Rectangle(pos=(x, y), size=(w, h))

    def play_tone(self, frequency):
        self.app.play_tone(frequency)

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        x, y = touch.pos
        time_pos = x / self.px_per_sec
        pitch_index = int(y / self.row_height)
        if pitch_index >= len(self.pitches) or pitch_index < 0:
            return False
        pitch = self.pitches[pitch_index]

        # Check for existing note collision
        hit_note = None
        for note in self.notes:
            note_x = note['start'] * self.px_per_sec
            note_y = note['pitch_index'] * self.row_height
            note_w = note['duration'] * self.px_per_sec
            note_h = self.row_height
            if note_x <= x <= note_x + note_w and note_y <= y <= note_y + note_h:
                hit_note = note
                break

        if hit_note:
            self.notes.remove(hit_note)
            self.play_tone(pitch)
        else:
            duration = 0.5
            new_note = {'start': time_pos, 'duration': duration, 'pitch_index': pitch_index}
            self.notes.append(new_note)
            self.play_tone(pitch)

        self.update_notes()
        return True