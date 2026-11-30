
import json
import math
from pathlib import Path
from PIL import Image, ImageDraw

WIDTH = 1280
HEIGHT = 720

OUTPUT = Path("images")
OUTPUT.mkdir(exist_ok=True)

story = json.loads(
    Path("episodes/episode.json").read_text(
        encoding="utf-8"
    )
)


def background(place):

    place = place.lower()

    space = any(
        word in place
        for word in ["space", "planet", "galaxy"]
    )

    image = Image.new(
        "RGB",
        (WIDTH, HEIGHT),
        "#18254B" if space else "#9DE4FF"
    )

    draw = ImageDraw.Draw(image)

    if space:

        for i in range(90):
            x = (i * 173 + 45) % WIDTH
            y = (i * 97 + 20) % HEIGHT

            draw.ellipse(
                (x, y, x + 5, y + 5),
                fill="white"
            )

        draw.ellipse(
            (850, 50, 1060, 260),
            fill="#D9A5FF"
        )

        draw.rectangle(
            (0, 530, WIDTH, HEIGHT),
            fill="#8875BB"
        )

    else:

        draw.ellipse(
            (1000, 45, 1140, 185),
            fill="#FFE066"
        )

        for x in [80, 450, 800]:
            for dx, dy in [(0, 20), (50, 0), (100, 25)]:
                draw.ellipse(
                    (x + dx, 70 + dy,
                     x + dx + 100, 140 + dy),
                    fill="white"
                )

        draw.ellipse(
            (-300, 330, 850, 1000),
            fill="#9DDC78"
        )

        draw.ellipse(
            (450, 320, 1600, 1000),
            fill="#7DCB69"
        )

        draw.rectangle(
            (0, 530, WIDTH, HEIGHT),
            fill="#83D475"
        )

        for x in [90, 300, 990, 1170]:

            draw.rounded_rectangle(
                (x, 280, x + 35, 550),
                radius=12,
                fill="#94613D"
            )

            draw.ellipse(
                (x - 70, 180, x + 110, 380),
                fill="#42A85A"
            )

        for i in range(25):

            x = (i * 137 + 30) % WIDTH
            y = 560 + (i * 53) % 140

            draw.ellipse(
                (x, y, x + 12, y + 12),
                fill="#FFF2A8"
            )

    return image


def character(image, name, x, y, phase=0):

    draw = ImageDraw.Draw(image)

    y += int(math.sin(phase) * 8)

    colors = {
        "Benny": "#FFF8F0",
        "Teddy": "#B98455",
        "Luna": "#F4A340"
    }

    color = colors.get(name, "#E4C9A0")
    outline = "#60483E"

    draw.ellipse(
        (x - 95, y + 145, x + 95, y + 175),
        fill="#718B65"
    )

    draw.ellipse(
        (x - 68, y + 20, x + 68, y + 155),
        fill=color,
        outline=outline,
        width=4
    )

    draw.ellipse(
        (x - 90, y + 65, x - 45, y + 115),
        fill=color,
        outline=outline,
        width=3
    )

    draw.ellipse(
        (x + 45, y + 65, x + 90, y + 115),
        fill=color,
        outline=outline,
        width=3
    )

    if name == "Benny":

        for dx in [-45, 15]:

            draw.rounded_rectangle(
                (x + dx, y - 180,
                 x + dx + 35, y - 65),
                radius=18,
                fill=color,
                outline=outline,
                width=3
            )

            draw.rounded_rectangle(
                (x + dx + 8, y - 165,
                 x + dx + 27, y - 80),
                radius=10,
                fill="#F5A9C0"
            )

    elif name == "Teddy":

        for dx in [-95, 35]:

            draw.ellipse(
                (x + dx, y - 120,
                 x + dx + 60, y - 60),
                fill=color,
                outline=outline,
                width=4
            )

    elif name == "Luna":

        draw.polygon(
            [(x - 75, y - 40),
             (x - 70, y - 140),
             (x - 10, y - 75)],
            fill=color,
            outline=outline
        )

        draw.polygon(
            [(x + 75, y - 40),
             (x + 70, y - 140),
             (x + 10, y - 75)],
            fill=color,
            outline=outline
        )

    draw.ellipse(
        (x - 80, y - 100, x + 80, y + 50),
        fill=color,
        outline=outline,
        width=4
    )

    for dx in [-33, 33]:

        draw.ellipse(
            (x + dx - 17, y - 55,
             x + dx + 17, y - 15),
            fill="white"
        )

        draw.ellipse(
            (x + dx - 8, y - 45,
             x + dx + 8, y - 22),
            fill="#302A29"
        )

        draw.ellipse(
            (x + dx - 5, y - 43,
             x + dx + 1, y - 37),
            fill="white"
        )

    draw.ellipse(
        (x - 10, y - 10, x + 10, y + 4),
        fill="#D67F83"
    )

    draw.arc(
        (x - 25, y - 5, x + 25, y + 30),
        0, 180,
        fill=outline,
        width=4
    )

    for dx in [-52, 52]:

        draw.ellipse(
            (x + dx - 12, y + 2,
             x + dx + 12, y + 15),
            fill="#F5B1B1"
        )


def render_scene(scene, phase=0):

    image = background(
        str(scene.get("background", "forest"))
    )

    names = scene.get("characters", [])

    names = [
        name for name in names
        if name in ["Benny", "Teddy", "Luna"]
    ]

    if not names:
        names = ["Benny", "Teddy", "Luna"]

    names = list(dict.fromkeys(names))[:3]

    spacing = WIDTH // (len(names) + 1)

    for i, name in enumerate(names):

        character(
            image,
            name,
            spacing * (i + 1),
            400,
            phase + i
        )

    return image


def main():

    for index, scene in enumerate(
        story["scenes"], start=1
    ):

        image = render_scene(scene)

        path = OUTPUT / f"scene_{index:02d}.png"

        image.save(path)

        print("SUCCESS:", path.name)

    print("ALL CARTOON SCENES GENERATED")


if __name__ == "__main__":
    main()
