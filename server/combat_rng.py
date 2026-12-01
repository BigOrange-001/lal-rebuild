"""Seeded combat and drop streams shared with the ActionScript client."""

STATE_COUNT = 0xFFFFFFFF
ZERO_SEED = 0x6D2B79F5


def int32(value):
    value = int(value) & STATE_COUNT
    return value - 0x100000000 if value & 0x80000000 else value


def as3_remainder(dividend, divisor):
    return dividend % divisor if dividend >= 0 else -((-dividend) % divisor)


class CombatRandom:
    def __init__(self, seed=82684):
        self.seed = self.seed2 = int32(seed)
        self.calls = 0

    def get_random(self, maximum=100):
        if not isinstance(maximum, int) or not 0 < maximum <= 0x7FFFFFFF:
            raise ValueError('maximum must be a positive signed 32-bit integer')
        state = (self.seed & STATE_COUNT) or ZERO_SEED
        limit = STATE_COUNT - STATE_COUNT % maximum
        while True:
            state ^= (state << 13) & STATE_COUNT
            state ^= state >> 17
            state ^= (state << 5) & STATE_COUNT
            sample = state - 1
            if sample < limit:
                break
        self.seed = int32(state)
        self.calls += 1
        return sample % maximum

    def get_random2(self, maximum=100):
        if not isinstance(maximum, int) or maximum <= 0:
            raise ValueError('maximum must be a positive integer')
        # Keep the separate drop stream compatible with existing seeds.
        shifted = int32(int32(self.seed2 + 9991) << 3)
        self.seed2 = as3_remainder(shifted + 6700417, 239641)
        return as3_remainder(self.seed2, maximum)
