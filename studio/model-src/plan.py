"""Jay's 1-bedroom: the plan as data, in metres. x runs left (TV wall) to right, y runs from the front windows (0) to the back wall (6.40)."""
W, D, H, EXT, INT = 9.75, 6.40, 2.743, 0.18, 0.114
PX0, PX1 = 5.64, 5.754           # wall between the living side and the bedroom side
BY0, BY1 = 3.96, 4.074           # wall between bedroom and bath/closet
CX0, CX1 = 8.30, 8.414           # wall between bath and closet
ROOMS = {"Living room": (0, 0, PX0, 4.0), "Kitchen": (0, 4.0, 4.1, D), "Entry": (4.1, 4.0, PX0, D), "Bedroom": (PX1, 0, W, BY0),
         "Bathroom": (PX1, BY1, CX0, D), "Closet": (CX1, BY1, W, D)}
DOORS = {"entry": ("h", D, 4.45, 5.364, "closed"), "bedroom": ("v", PX0, 2.55, 3.464, "open"), "bath": ("v", PX0, 4.80, 5.664, "open"),
         "closet": ("h", BY0, 8.42, 9.28, "closed")}
WINDOWS = [(0.9, 2.5), (3.1, 4.7), (6.95, 8.55)]      # all on the front wall, sill 0.85, head 2.35
# name: (x0, y0, x1, y1, blocks walking, is new)
F = {
 "Rug": (1.15, .475, 3.59, 3.525, 0, 0), "Console": (.05, 1.0, .49, 3.0, 1, 0), "TV": (.032, 1.265, .116, 2.735, 0, 0),
 "SnakePlant": (.06, .08, .51, .53, 1, 0), "Bench": (.75, .06, 1.95, .44, 1, 0), "Bookshelf": (.02, 3.3, .36, 4.1, 1, 0),
 "CoffeeTable": (1.54, 1.425, 2.16, 2.575, 1, 0), "Pouf": (1.9, .72, 2.39, 1.21, 1, 0), "Sofa": (2.936, .9, 3.879, 3.1, 1, 0),
 "SofaConsole": (3.92, 1.05, 4.22, 2.95, 1, 0), "ArcLamp": (3.34, 3.17, 3.70, 3.53, 1, 0), "Tripod": (4.80, .16, 5.60, .96, 1, 0),
 "Arcade": (4.78, 3.62, 5.64, 4.28, 1, 0),
 "Desk": (PX1, .35, 6.444, 1.95, 1, 0), "Chair": (6.36, .85, 7.02, 1.45, 1, 0), "Bed": (7.60, 1.0, 9.74, 2.8, 1, 0),
 "Nightstand": (9.30, 2.87, 9.74, 3.32, 1, 0), "RubberPlant": (9.12, .1, 9.68, .66, 1, 0),
 "Fridge": (.02, 5.68, .93, D, 1, 1), "Counter": (.93, 5.765, 4.04, D, 1, 1), "Island": (1.35, 4.085, 2.87, 4.695, 1, 1),
 "Stool1": (1.55, 3.93, 1.95, 4.085, 1, 1), "Stool2": (2.27, 3.93, 2.67, 4.085, 1, 1),
 "Vanity": (6.10, BY1, 7.014, 4.607, 1, 1), "Toilet": (7.44, BY1, 7.82, 4.785, 1, 1), "Tub": (6.776, 5.638, CX0, D, 1, 1),
 "TowelShelf": (PX1, 6.05, 6.45, D, 1, 1),
}
RANGE = (2.0, 2.762); SINK = (3.05, 3.80)
TAPS = {"TV": (.16, 2.0), "Remote": (1.80, 1.63), "Ebook": (4.07, 1.65), "TikTok phone": (5.1, .66), "Arcade": (5.2, 3.95), "Laptop": (6.05, 1.15), "Contact photo": (9.70, 1.9)}
