SCROLL = 71056
STONES = (28400, 28404, 28408, 28412, *range(28430, 28444))
RECIPES = {vnum: 1363 + index for index, vnum in enumerate(STONES)}
STRENGTH = dict(zip(range(28430, 28444), (10, 10, 30, 30, 30, 30, 30, 10, 10, 10, 650, 1000, 30, 35)))
DROPS = {2311:'0.002', 8025:'0.10', 8026:'0.16', 8027:'0.24'}
