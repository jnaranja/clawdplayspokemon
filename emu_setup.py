import time
from pyboy import PyBoy
from pyboy.utils import WindowEvent
from PIL import Image
import numpy as np

# Initialize PyBoy with the path to your ROM
pyboy = PyBoy('pokemon.gbc')

print(pyboy.cartridge_title)

pokemon = pyboy.game_wrapper

file = open("gold.gbc.state", "rb")
pyboy.load_state(file)

# Start the game
while pyboy.tick():
    # simple file to run the emu to setup a state
    pass

