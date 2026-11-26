"""Visible double-tap motion heuristic, NOT a physical contact sensor."""
import math


class DoubleTap:
    def __init__(self, amplitude=7):
        self.amplitude = amplitude
        self.reset()

    def reset(self):
        self.anchor = None
        self.ready_at = 0
        self.last_time = None
        self.peak = None
        self.peak_distance = 0
        self.started = 0
        self.first = None
        self.cooldown = 0
        self.progress = 0

    def update(self, point, now):
        if point is None:
            self.reset()
            return None
        if self.last_time is not None and now-self.last_time > .3:
            self.reset()
        self.last_time = now
        if now < self.cooldown:
            return None
        if self.anchor is None:
            self.anchor = point
            self.ready_at = now + .12
            return None
        if self.first and now-self.first['time'] > .9:
            self.first = None
            self.progress = 0
        distance = math.dist(point, self.anchor)
        if self.peak is None:
            if now < self.ready_at:
                if distance > 3:
                    self.anchor = point
                    self.ready_at = now + .12
                return None
            if distance >= self.amplitude:
                self.peak = point
                self.peak_distance = distance
                self.started = now
            return None
        if distance > self.peak_distance:
            self.peak, self.peak_distance = point, distance
        # A travelling finger must not drag an old candidate across the board.
        if distance > self.amplitude*4 or now-self.started > .5:
            self.reset()
            self.anchor = point
            self.ready_at = now + .12
            self.last_time = now
            return None
        if distance <= self.amplitude*.4:
            peak = self.peak
            vector = (peak[0]-self.anchor[0], peak[1]-self.anchor[1])
            duration = now-self.started
            self.peak = None
            if duration < .04:
                return None
            previous = self.first
            if previous and .10 <= now-previous['time'] <= .9:
                dot = sum(a*b for a,b in zip(vector, previous['vector']))
                norms = math.hypot(*vector)*math.hypot(*previous['vector'])
                if norms and dot/norms > .65 and math.dist(peak, previous['point']) <= max(10,self.amplitude*1.5):
                    result = tuple((a+b)/2 for a,b in zip(peak,previous['point']))
                    self.reset()
                    self.cooldown = now+.45
                    self.last_time = now
                    return result
            self.first = {'point':peak,'vector':vector,'time':now}
            self.progress = 1
        return None
