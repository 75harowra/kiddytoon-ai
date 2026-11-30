import json
import math
import random
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageColor

WIDTH = 1280
HEIGHT = 720

OUTPUT = Path("images")
OUTPUT.mkdir(exist_ok=True)

story = json.loads(
    Path("episodes/episode.json").read_text(
        encoding="utf-8"
    )
)


def gradient(top, bottom):

    image = Image.new("RGB", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(image)

    a = ImageColor.getrgb(top)
    b = ImageColor.getrgb(bottom)

    for y in range(HEIGHT):

        t = y / HEIGHT

        color = tuple(
            int(a[i] * (1-t) + b[i] * t)
            for i in range(3)
        )

        draw.line(
            (0, y, WIDTH, y),
            fill=color
        )

    return image


@lru_cache(maxsize=12)
def background(place):

    place = place.lower()

    space = any(
        word in place
        for word in ["space", "planet", "galaxy"]
    )

    rng = random.Random(42)

    if space:

        image = gradient(
            "#101633", "#6551A0"
        )

        draw = ImageDraw.Draw(image)

        for i in range(160):

            x = rng.randrange(WIDTH)
            y = rng.randrange(HEIGHT)
            r = rng.choice([1, 2, 3])

            draw.ellipse(
                (x-r, y-r, x+r, y+r),
                fill="#FFF7DA"
            )

        draw.ellipse(
            (850, 50, 1080, 280),
            fill="#D9A5FF"
        )

        draw.ellipse(
            (-200, 510, 1500, 1100),
            fill="#8875BB"
        )

        return image

    image = gradient(
        "#54B9F5", "#E1F9FF"
    )

    draw = ImageDraw.Draw(image)

    for r in range(100, 45, -1):

        draw.ellipse(
            (1080-r, 100-r,
             1080+r, 100+r),
            fill=(
                255,
                min(255, 220 + (100-r)//2),
                min(255, 120 + r)
            )
        )

    for x, y in [
        (100, 90),
        (440, 60),
        (780, 130)
    ]:

        for dx, dy, r in [
            (0, 20, 45),
            (50, 0, 60),
            (110, 20, 45)
        ]:

            draw.ellipse(
                (x+dx-r, y+dy-r,
                 x+dx+r, y+dy+r),
                fill="#F8FDFF"
            )

    draw.ellipse(
        (-300, 290, 850, 950),
        fill="#A5D998"
    )

    draw.ellipse(
        (400, 300, 1650, 1000),
        fill="#7FC58A"
    )

    for y in range(480, HEIGHT):

        t = (y-480) / 240

        draw.line(
            (0, y, WIDTH, y),
            fill=(
                int(135-35*t),
                int(208-30*t),
                int(95-30*t)
            )
        )

    for x in [80, 260, 1030, 1210]:

        draw.rounded_rectangle(
            (x, 250, x+42, 535),
            radius=18,
            fill="#92603C"
        )

        draw.rounded_rectangle(
            (x+5, 270, x+16, 525),
            radius=5,
            fill="#BC8657"
        )

        for dx, dy, r in [
            (-45, 0, 75),
            (45, 0, 80),
            (0, -70, 90),
            (0, 45, 85)
        ]:

            cx = x+20+dx
            cy = 250+dy

            draw.ellipse(
                (cx-r, cy-r, cx+r, cy+r),
                fill="#328C4C"
            )

            draw.ellipse(
                (cx-r+10, cy-r+5,
                 cx+r-15, cy+r-20),
                fill="#53AE59"
            )

            draw.ellipse(
                (cx-r+25, cy-r+12,
                 cx+15, cy+5),
                fill="#75C96B"
            )

    for i in range(110):

        x = rng.randrange(WIDTH)
        y = rng.randrange(550, HEIGHT)
        h = rng.randrange(6, 20)

        draw.line(
            (x, y, x-4, y-h),
            fill="#438F40",
            width=2
        )

        if i % 3 == 0:

            color = rng.choice([
                "#FFF5B0",
                "#FFFFFF",
                "#FFA8CE",
                "#E0C1FF"
            ])

            for angle in range(0, 360, 72):

                a = math.radians(angle)

                px = x + math.cos(a)*5
                py = y-h + math.sin(a)*5

                draw.ellipse(
                    (px-4, py-4,
                     px+4, py+4),
                    fill=color
                )

            draw.ellipse(
                (x-3, y-h-3,
                 x+3, y-h+3),
                fill="#F5B93F"
            )

    return image


def shaded(draw, box, color):

    rgb = ImageColor.getrgb(color)

    x1, y1, x2, y2 = box

    for i in range(18):

        t = i / 17

        shade = tuple(
            min(255, int(
                c * (0.76 + 0.24*t)
                + 12*t
            ))
            for c in rgb
        )

        dx = (x2-x1)*0.20*t
        dy = (y2-y1)*0.20*t

        draw.ellipse(
            (
                x1+dx,
                y1+dy*0.45,
                x2-dx*1.6,
                y2-dy*1.7
            ),
            fill=shade
        )


@lru_cache(maxsize=8)
def character_sprite(name):

    image = Image.new(
        "RGBA", (260, 400),
        (0, 0, 0, 0)
    )

    draw = ImageDraw.Draw(image)

    x = 130
    y = 210

    colors = {
        "Benny": "#FFF8F0",
        "Teddy": "#B98455",
        "Luna": "#F4A340"
    }

    color = colors.get(name, "#E4C9A0")

    if name == "Benny":

        for dx in [-45, 15]:

            draw.rounded_rectangle(
                (x+dx, y-180,
                 x+dx+35, y-65),
                radius=18,
                fill=color
            )

            draw.rounded_rectangle(
                (x+dx+8, y-165,
                 x+dx+27, y-80),
                radius=10,
                fill="#F5A9C0"
            )

    elif name == "Teddy":

        for dx in [-95, 35]:

            shaded(
                draw,
                (x+dx, y-120,
                 x+dx+60, y-60),
                color
            )

            draw.ellipse(
                (x+dx+15, y-105,
                 x+dx+45, y-75),
                fill="#E9B798"
            )

    elif name == "Luna":

        for side in [-1, 1]:

            draw.polygon(
                [
                    (x+side*75, y-40),
                    (x+side*70, y-140),
                    (x+side*10, y-75)
                ],
                fill=color
            )

            draw.polygon(
                [
                    (x+side*60, y-65),
                    (x+side*65, y-120),
                    (x+side*30, y-78)
                ],
                fill="#F6C5A3"
            )

        shaded(
            draw,
            (x+35, y+50,
             x+120, y+130),
            color
        )

    for dx in [-45, 10]:

        shaded(
            draw,
            (x+dx, y+120,
             x+dx+45, y+170),
            color
        )

    shaded(
        draw,
        (x-68, y+20,
         x+68, y+155),
        color
    )

    draw.ellipse(
        (x-42, y+55,
         x+42, y+135),
        fill="#FFF0D5"
    )

    for dx in [-90, 45]:

        shaded(
            draw,
            (x+dx, y+65,
             x+dx+45, y+115),
            color
        )

    shaded(
        draw,
        (x-80, y-100,
         x+80, y+50),
        color
    )

    draw.ellipse(
        (x-48, y-12,
         x+48, y+42),
        fill="#FFF1DD"
    )

    for dx in [-33, 33]:

        draw.ellipse(
            (x+dx-17, y-55,
             x+dx+17, y-15),
            fill="white"
        )

        draw.ellipse(
            (x+dx-11, y-49,
             x+dx+11, y-20),
            fill="#795034"
        )

        draw.ellipse(
            (x+dx-7, y-45,
             x+dx+7, y-22),
            fill="#292322"
        )

        draw.ellipse(
            (x+dx-5, y-43,
             x+dx+2, y-36),
            fill="white"
        )

    draw.ellipse(
        (x-10, y-10,
         x+10, y+4),
        fill="#C77B83"
    )

    draw.arc(
        (x-25, y-5,
         x+25, y+30),
        0, 180,
        fill="#60483E",
        width=4
    )

    for dx in [-52, 52]:

        draw.ellipse(
            (x+dx-12, y+2,
             x+dx+12, y+15),
            fill="#F5B1B1"
        )

    return image


@lru_cache(maxsize=1)
def shadow_sprite():

    image = Image.new(
        "RGBA", (220, 60),
        (0, 0, 0, 0)
    )

    draw = ImageDraw.Draw(image)

    draw.ellipse(
        (20, 15, 200, 45),
        fill=(30, 65, 30, 100)
    )

    return image.filter(
        ImageFilter.GaussianBlur(8)
    )


def character(image, name, x, y, phase=0):

    y += int(math.sin(phase)*8)

    shadow = shadow_sprite()

    image.paste(
        shadow,
        (x-110, y+130),
        shadow
    )

    sprite = character_sprite(name)

    image.paste(
        sprite,
        (x-130, y-210),
        sprite
    )


def render_scene(scene, phase=0):

    image = background(
        str(scene.get("background", "forest"))
    ).copy()

    names = scene.get("characters", [])

    names = [
        name for name in names
        if name in ["Benny", "Teddy", "Luna"]
    ]

    if not names:
        names = ["Benny", "Teddy", "Luna"]

    names = list(dict.fromkeys(names))[:3]

    spacing = WIDTH // (len(names)+1)

    for i, name in enumerate(names):

        character(
            image,
            name,
            spacing*(i+1),
            400,
            phase+i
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
