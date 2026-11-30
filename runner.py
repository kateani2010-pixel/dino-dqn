"""Локальная игровая среда T-Rex Runner."""

import random
from dataclasses import dataclass

WIDTH, HEIGHT, GROUND = 680, 280, 224
DINO_X, DINO_WIDTH = 82, 24
STAND_HEIGHT, DUCK_HEIGHT = 32, 14
ACTIONS = ("бег", "прыжок", "присед")
# Размер наблюдения совпадает с числом входов сети.
OBSERVATION_SIZE = 9


@dataclass
class Obstacle:
    """Прямоугольник препятствия. Высота bottom отсчитывается от земли."""

    kind: str
    x: float
    width: int
    height: int
    bottom: int


class Runner:
    """Один игровой шаг возвращает наблюдение, награду и признак столкновения."""

    def __init__(self, seed):
        # У среды свой генератор, поэтому одинаковый seed задаёт те же препятствия.
        self.rng = random.Random(seed)
        self.y = self.velocity = 0.0
        self.tick = self.passed = 0
        self.speed = 6.0
        self.ducking = False
        self.obstacle = self.spawn(230)

    def spawn(self, x):
        # У каждой птицы свой просвет под препятствием.
        kind = self.rng.choice(("cactus", "cactus", "low", "middle", "high"))
        if kind == "cactus":
            return Obstacle(kind, x, self.rng.randint(18, 30), 23, 0)
        bottom = {"low": 8, "middle": 20, "high": 43}[kind]
        return Obstacle(kind, x, 28, 13, bottom)

    def observe(self):
        obstacle = self.obstacle
        # Геометрия и скорость идут в сеть как числа примерно одного масштаба.
        return (
            (obstacle.x - DINO_X - DINO_WIDTH) / self.speed / 30,
            obstacle.width / self.speed / 6,
            self.speed / 10,
            self.y / 52,
            self.velocity / 11,
            float(obstacle.kind == "cactus"),
            float(obstacle.kind == "low"),
            float(obstacle.kind == "middle"),
            float(obstacle.kind == "high"),
        )

    def step(self, action):
        # Удержание вниз действует на текущий кадр. Прыжок начинается с земли.
        grounded = self.y == 0
        jumping = grounded and action == 1
        self.ducking = grounded and action == 2
        if jumping:
            self.velocity = 10.5
        if jumping or not grounded:
            self.y = max(0.0, self.y + self.velocity)
            self.velocity = self.velocity - 1.15 if self.y else 0.0

        # Скорость плавно растёт. По очкам можно сравнивать длину забегов.
        self.tick += 1
        self.speed = min(9.5, 6 + self.tick * 0.003)
        obstacle = self.obstacle
        obstacle.x -= self.speed
        height = DUCK_HEIGHT if self.ducking else STAND_HEIGHT

        # Проверяем пересечение по горизонтали и по вертикали независимо.
        horizontal = obstacle.x < DINO_X + DINO_WIDTH and obstacle.x + obstacle.width > DINO_X
        vertical = self.y < obstacle.bottom + obstacle.height and self.y + height > obstacle.bottom
        crashed = horizontal and vertical
        reward = 0.005 - 0.025 * jumping - 0.006 * self.ducking
        if crashed:
            reward = -1.0
        elif obstacle.x + obstacle.width <= DINO_X:
            self.passed += 1
            reward += 0.5
            self.obstacle = self.spawn(DINO_X + self.rng.randint(133, 230))
        return self.observe(), reward, crashed
