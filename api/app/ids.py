"""Gerador de ids da aplicacao para o MongoDB (que nao tem AUTO_INCREMENT).

Id de 63 bits, sem ida ao banco: ms desde 2026-01-01 (41 bits) | no (10 bits) | sequencia (12 bits).
O "no" e o pid do worker, entao varios workers geram ids distintos sem coordenacao."""
import time

EPOCH_MS = 1_767_225_600_000  # 2026-01-01T00:00:00Z


class IdGenerator:
    def __init__(self, node):
        self.node = node & 0x3FF
        self.last_ms = -1
        self.seq = 0

    def next(self):
        ms = max(int(time.time() * 1000) - EPOCH_MS, self.last_ms)
        if ms == self.last_ms:
            self.seq = (self.seq + 1) & 0xFFF
            if self.seq == 0:  # 4096 ids no mesmo milissegundo: avanca 1 ms
                ms += 1
        else:
            self.seq = 0
        self.last_ms = ms
        return (ms << 22) | (self.node << 12) | self.seq
