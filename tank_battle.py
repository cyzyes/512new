#!/usr/bin/env python3
"""
坦克大战 — 使用方向键/WASD 移动，空格开火。消灭所有敌方坦克获胜。

虚拟环境与依赖（在项目根目录执行，需本机已安装 Python 3）::

    ./setup_venv.sh
    ./venv/bin/python tank_battle.py

若系统提示缺少开发者工具，请先安装 Xcode Command Line Tools（终端执行 xcode-select --install），
或使用 Homebrew 等方式安装独立的 Python 3。
"""

from __future__ import annotations

import math
import random
import sys
from dataclasses import dataclass
from enum import Enum, auto

import pygame

# --- 常量 ---
SCREEN_W, SCREEN_H = 800, 600
FPS = 60
TILE = 40
PLAYER_SPEED = 3
ENEMY_SPEED = 1.5
BULLET_SPEED = 8
RELOAD_MS = 450
ENEMY_RELOAD_MS = 1200

BLACK = (20, 22, 28)
GRAY = (55, 58, 68)
GREEN = (72, 160, 72)
RED = (200, 64, 64)
YELLOW = (230, 200, 80)
WHITE = (235, 238, 245)
STEEL = (120, 125, 140)


class Dir(Enum):
    UP = auto()
    DOWN = auto()
    LEFT = auto()
    RIGHT = auto()


DIR_VEC = {
    Dir.UP: (0, -1),
    Dir.DOWN: (0, 1),
    Dir.LEFT: (-1, 0),
    Dir.RIGHT: (1, 0),
}


def rects_overlap(a: pygame.Rect, b: pygame.Rect) -> bool:
    return a.colliderect(b)


@dataclass
class Bullet:
    rect: pygame.Rect
    direction: Dir
    owner_is_player: bool

    def update(self) -> None:
        vx, vy = DIR_VEC[self.direction]
        self.rect.x += int(vx * BULLET_SPEED)
        self.rect.y += int(vy * BULLET_SPEED)


class Tank:
    def __init__(
        self,
        x: float,
        y: float,
        color: tuple[int, int, int],
        is_player: bool,
    ) -> None:
        self.rect = pygame.Rect(int(x), int(y), 34, 34)
        self.color = color
        self.direction = Dir.UP
        self.is_player = is_player
        self.alive = True
        self._reload_until = 0

    def can_fire(self, now: int) -> bool:
        return now >= self._reload_until

    def mark_fired(self, now: int) -> None:
        delay = RELOAD_MS if self.is_player else ENEMY_RELOAD_MS
        self._reload_until = now + delay

    def muzzle_rect(self) -> pygame.Rect:
        cx, cy = self.rect.centerx, self.rect.centery
        vx, vy = DIR_VEC[self.direction]
        r = pygame.Rect(0, 0, 8, 8)
        r.center = (cx + vx * 22, cy + vy * 22)
        return r

    def draw(self, surf: pygame.Surface) -> None:
        pygame.draw.rect(surf, self.color, self.rect, border_radius=4)
        # 炮管
        mx, my = self.muzzle_rect().center
        cx, cy = self.rect.centerx, self.rect.centery
        pygame.draw.line(surf, STEEL, (cx, cy), (mx, my), 5)


def build_walls() -> list[pygame.Rect]:
    walls: list[pygame.Rect] = []
    # 外框内缩一格砖
    for gx in range(0, SCREEN_W // TILE):
        for gy in range(0, SCREEN_H // TILE):
            if gx in (0, SCREEN_W // TILE - 1) or gy in (0, SCREEN_H // TILE - 1):
                walls.append(pygame.Rect(gx * TILE, gy * TILE, TILE, TILE))
    # 中间障碍
    pattern = [
        (4, 3),
        (5, 3),
        (6, 3),
        (10, 3),
        (11, 3),
        (12, 3),
        (4, 8),
        (5, 8),
        (6, 8),
        (10, 8),
        (11, 8),
        (12, 8),
        (8, 5),
        (8, 6),
        (8, 7),
    ]
    for gx, gy in pattern:
        walls.append(pygame.Rect(gx * TILE, gy * TILE, TILE, TILE))
    return walls


def tank_blocked(tank: Tank, walls: list[pygame.Rect], others: list[Tank]) -> bool:
    for w in walls:
        if rects_overlap(tank.rect, w):
            return True
    for o in others:
        if o is tank or not o.alive:
            continue
        if rects_overlap(tank.rect, o.rect):
            return True
    return False


def try_move(tank: Tank, dx: int, dy: int, walls: list[pygame.Rect], others: list[Tank]) -> None:
    old = tank.rect.copy()
    tank.rect.x += dx
    tank.rect.y += dy
    tank.rect.clamp_ip(pygame.Rect(0, 0, SCREEN_W, SCREEN_H))
    if tank_blocked(tank, walls, others):
        tank.rect = old


def spawn_enemies(count: int, walls: list[pygame.Rect], player: Tank) -> list[Tank]:
    enemies: list[Tank] = []
    tries = 0
    while len(enemies) < count and tries < 500:
        tries += 1
        gx = random.randint(2, SCREEN_W // TILE - 4)
        gy = random.randint(2, 4)
        x = gx * TILE + 3
        y = gy * TILE + 3
        t = Tank(float(x), float(y), RED, False)
        if t.rect.colliderect(player.rect.inflate(120, 120)):
            continue
        blocked = False
        for w in walls:
            if rects_overlap(t.rect, w):
                blocked = True
                break
        if not blocked:
            enemies.append(t)
    return enemies


def main() -> None:
    pygame.init()
    pygame.display.set_caption("坦克大战 Tank Battle")
    screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("arial", 22)
    big_font = pygame.font.SysFont("arial", 36)

    walls = build_walls()
    player = Tank(SCREEN_W // 2 - 17, SCREEN_H - 120, GREEN, True)
    enemies = spawn_enemies(5, walls, player)
    bullets: list[Bullet] = []
    won = False
    lost = False

    def reset_level() -> None:
        nonlocal walls, player, enemies, bullets, won, lost
        walls = build_walls()
        player = Tank(SCREEN_W // 2 - 17, SCREEN_H - 120, GREEN, True)
        enemies = spawn_enemies(5, walls, player)
        bullets.clear()
        won = False
        lost = False

    running = True
    while running:
        now = pygame.time.get_ticks()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                if event.key == pygame.K_r and (won or lost):
                    reset_level()

        if not won and not lost:
            keys = pygame.key.get_pressed()
            dx = dy = 0
            if keys[pygame.K_LEFT] or keys[pygame.K_a]:
                dx -= PLAYER_SPEED
            if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
                dx += PLAYER_SPEED
            if keys[pygame.K_UP] or keys[pygame.K_w]:
                dy -= PLAYER_SPEED
            if keys[pygame.K_DOWN] or keys[pygame.K_s]:
                dy += PLAYER_SPEED
            if dx != 0 and dy != 0:
                dx = int(dx / math.sqrt(2))
                dy = int(dy / math.sqrt(2))
            if dx < 0:
                player.direction = Dir.LEFT
            elif dx > 0:
                player.direction = Dir.RIGHT
            elif dy < 0:
                player.direction = Dir.UP
            elif dy > 0:
                player.direction = Dir.DOWN
            all_tanks: list[Tank] = [player] + [e for e in enemies if e.alive]
            try_move(player, dx, dy, walls, all_tanks)

            if keys[pygame.K_SPACE] and player.can_fire(now):
                m = player.muzzle_rect()
                bullets.append(
                    Bullet(m.copy(), player.direction, True)
                )
                player.mark_fired(now)

            # 敌方简单 AI：朝玩家方向偶尔移动并射击
            for e in enemies:
                if not e.alive:
                    continue
                if random.random() < 0.02:
                    ex = player.rect.centerx - e.rect.centerx
                    ey = player.rect.centery - e.rect.centery
                    if abs(ex) > abs(ey):
                        e.direction = Dir.RIGHT if ex > 0 else Dir.LEFT
                    else:
                        e.direction = Dir.DOWN if ey > 0 else Dir.UP
                edx, edy = DIR_VEC[e.direction]
                edx = int(edx * ENEMY_SPEED)
                edy = int(edy * ENEMY_SPEED)
                try_move(e, edx, edy, walls, all_tanks)
                if e.can_fire(now) and random.random() < 0.015:
                    bullets.append(Bullet(e.muzzle_rect().copy(), e.direction, False))
                    e.mark_fired(now)

            # 子弹更新与碰撞
            alive_bullets: list[Bullet] = []
            for b in bullets:
                b.update()
                if not screen.get_rect().colliderect(b.rect):
                    continue
                hit_wall = any(rects_overlap(b.rect, w) for w in walls)
                if hit_wall:
                    continue
                removed = False
                if b.owner_is_player:
                    for e in enemies:
                        if e.alive and rects_overlap(b.rect, e.rect):
                            e.alive = False
                            removed = True
                            break
                else:
                    if player.alive and rects_overlap(b.rect, player.rect):
                        player.alive = False
                        lost = True
                        removed = True
                if not removed:
                    for other in bullets:
                        if other is b:
                            continue
                        if rects_overlap(b.rect, other.rect):
                            removed = True
                            break
                if not removed:
                    alive_bullets.append(b)
            bullets = alive_bullets

            if player.alive and all(not e.alive for e in enemies):
                won = True

        # 绘制
        screen.fill(BLACK)
        for w in walls:
            pygame.draw.rect(screen, GRAY, w)
            pygame.draw.rect(screen, STEEL, w, 2)
        if player.alive:
            player.draw(screen)
        for e in enemies:
            if e.alive:
                e.draw(screen)
        for b in bullets:
            col = YELLOW if b.owner_is_player else (255, 140, 100)
            pygame.draw.circle(screen, col, b.rect.center, 4)

        hint = font.render(
            "方向键/WASD 移动 | 空格开火 | R 重开 | ESC 退出",
            True,
            WHITE,
        )
        screen.blit(hint, (12, 8))

        if won:
            t = big_font.render("你赢了！按 R 再玩一局", True, YELLOW)
            screen.blit(t, t.get_rect(center=(SCREEN_W // 2, SCREEN_H // 2)))
        elif lost:
            t = big_font.render("游戏结束 — 按 R 重试", True, RED)
            screen.blit(t, t.get_rect(center=(SCREEN_W // 2, SCREEN_H // 2)))

        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()
    sys.exit(0)


if __name__ == "__main__":
    main()
