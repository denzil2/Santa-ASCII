# Santa-ASCII
# 🎅 Santa ASCII Particle Animation

A Christmas animation that runs **entirely inside your terminal**. Around 1,400 colourful ASCII characters start out scattered across the screen, then gather together and form a Santa Claus, with a decorated Christmas tree, a pile of gifts and a big **MERRY CHRISTMAS** banner.

Built with **Python 3 + NumPy** only. There are no images, no Pygame, no Matplotlib and no GUI libraries.

<!-- Add your screen recording here, for example: -->
<!-- ![Demo](demo.gif) -->

## ✨ The animation

| Stage | What happens |
|---|---|
| 1. Explosion | Hundreds of `* . + @ # % x` characters pop up at random positions |
| 2. Colour transition | The particles drift around and keep cycling through cyan, purple, green, pink, gold and blue |
| 3. Attraction | Each particle is pulled toward its own spot in the picture and spirals in |
| 4. Formation | Particles change into Santa's real colours as they arrive |
| 5. Final display | Santa stays formed while snow falls, sparkles twinkle and a light sweeps across the scene |

**What you'll see in the final scene:** Santa with a red hat and white pom-pom, a white beard and moustache, a peach face with rosy cheeks, still eyes, a red suit, a black belt with a gold buckle, hands and boots. A decorated Christmas tree with presents stands on one side, and a stack of wrapped gifts is on the other.

## 🚀 Quick start

```bash
# 1. Install the only dependency
pip install numpy

# 2. Run it
python christmas_tree.py
```

Press **`q`** or **`Ctrl+C`** to quit. The terminal is restored to normal when you exit.

## ⚙️ Options

```bash
python christmas_tree.py --fps 30 --speed 1.0 --seed 7 --duration 0
```

| Option | Default | Description |
|---|---|---|
| `--fps` | `30` | Target frame rate |
| `--speed` | `1.0` | Animation speed multiplier (`2.0` is twice as fast) |
| `--seed` | random | Fixed random seed, so the animation is the same every time |
| `--duration` | `0` | Quit automatically after N seconds (`0` = run until you quit) |

## 🖥️ Terminal tips

- Use a **true-colour terminal**: Windows Terminal, the VS Code terminal, iTerm2 and most modern terminals work.
- **Maximise the window** for the best detail. Santa scales to the terminal size.
  - Minimum: 50 × 18
  - Big MERRY CHRISTMAS banner: 90 × 30 or larger
  - Best detail: about 120 × 36
- The animation must be run in an interactive terminal, not piped to a file.

## 🔧 How it works

- Every particle's position, velocity, target and colour lives in **NumPy arrays**, so thousands of particles update in one step each frame.
- Santa, the tree and the gifts are drawn from a small colour-coded text template, which is scaled to your terminal size. Each cell of the template becomes one particle with its own target.
- While flying, particles follow a smooth wave field. Once attraction starts, a damped spring plus a small swirl pulls them in. Start times are staggered, so they stream in one by one.
- Colours are blended with NumPy from a cycling palette to Santa's final colours as each particle nears its target, and are sent as **24-bit ANSI escape codes**.
- Only cells that changed since the previous frame are redrawn, which keeps the animation smooth.
- The eyes and gifts are kept perfectly still in the final scene, so they look solid.
- `Ctrl+C`, `q` and termination signals all restore the cursor, colours and screen.

## 📋 Requirements

- Python 3.8 or newer
- NumPy

## 📄 License

MIT. Feel free to use, modify and share.

---

🎄 Merry Christmas! If you like it, give the repo a ⭐