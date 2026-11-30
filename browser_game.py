"""Показывает Python-игру в локальной вкладке браузера."""

import json
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from runner import ACTIONS, DINO_WIDTH, DINO_X, DUCK_HEIGHT, GROUND, STAND_HEIGHT, Runner


def show_game(policy, seed):
    # Общая среда одна: браузер запрашивает кадры, а Python выбирает действия.
    game = Runner(seed)
    episode = 1
    crashed = False
    best_score = 0
    page = Path(__file__).with_name("game.html").read_bytes()
    sprites = Path(__file__).with_name("chrome-dino-sprites.png").read_bytes()

    class Handler(BaseHTTPRequestHandler):
        def send_data(self, content, content_type):
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(content)

        def do_GET(self):
            if self.path == "/":
                self.send_data(page, "text/html; charset=utf-8")
            elif self.path == "/chrome-dino-sprites.png":
                self.send_data(sprites, "image/png")
            else:
                self.send_error(404)

        def do_POST(self):
            nonlocal game, episode, crashed, best_score
            if self.path != "/frame":
                self.send_error(404)
                return
            # Заголовок приходит из нашей страницы. Запросы с другого сайта
            # не смогут добавить его без разрешения CORS.
            if self.headers.get("X-Dino-Frame") != "1":
                self.send_error(403)
                return
            if crashed:
                episode += 1
                game = Runner(seed + episode - 1)
            action = policy(game.observe())
            _, _, crashed = game.step(action)
            best_score = max(best_score, game.passed)
            obstacle = game.obstacle
            player_height = DUCK_HEIGHT if game.ducking else STAND_HEIGHT
            # Передаём координаты холста, поэтому браузеру не нужна копия физики.
            frame = dict(
                episode=episode, score=game.passed, action=ACTIONS[action], crashed=crashed,
                best=best_score, tick=game.tick, airborne=game.y > 0, ducking=game.ducking,
                ground=GROUND,
                player=[DINO_X, GROUND - game.y - player_height, DINO_WIDTH, player_height],
                obstacle=[obstacle.x, GROUND - obstacle.bottom - obstacle.height,
                          obstacle.width, obstacle.height, obstacle.kind],
            )
            self.send_data(json.dumps(frame).encode("utf-8"), "application/json")

        def log_message(self, _format, *args):
            # Запросы поступают каждый кадр. Консоль оставляем для адреса запуска.
            pass

    # Нулевой порт выбирает операционная система, а 127.0.0.1 ограничивает доступ ПК.
    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"Игра: {url} | Ctrl+C — остановить", flush=True)
        webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
