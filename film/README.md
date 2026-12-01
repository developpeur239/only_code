# Les dents qui manquent

Court métrage de Noël, 25 s, sans paroles (scénario : `TREATMENT.md`).

## Reproduire le film

Prérequis : le module Python `bpy` (Blender 5.3), numpy, scikit-image, ffmpeg, et les échantillons
VSCO 2 Community Edition (CC0, cordes `susvib` et harpe), qui ne sont pas inclus dans le dépôt.

```sh
cd film/src
python film.py audit ../qa/audit.md                 # contrôle : picots/notes, collisions de la souris, accessoires
python film.py render OUT 1 600 12 100              # 600 images 1920x804, Cycles 12 spp ; reprend là où il s'est arrêté
python music.py music.wav CHEMIN_VSCO               # musique et bruitages synchronisés sur score.py
ffmpeg -framerate 24 -i OUT/f%04d.png -i music.wav -c:v libx264 -pix_fmt yuv420p -crf 18 \
       -c:a aac -b:a 192k -shortest les_dents_qui_manquent.mp4
```

Sur un processeur sans carte graphique, comptez environ 16 à 27 s par image, soit environ 4 h pour le film.

## Organisation

- `score.py` : la partition et l'horloge du tambour. L'image et le son lisent les mêmes nombres.
- `box.py` : la boîte à musique (un picot par note, une lame par dent).
- `mouse.py` : la souris (corps implicite, fourrure, squelette).
- `film.py` : la scène, les cinq plans, l'animation et l'audit.
- `music.py` : la boîte à musique synthétisée, les cordes, la harpe et les bruitages.
