# Production

## Animation sur Blender

J'ai fait mon animation sur Blender, en style 2D : des formes simples et des couleurs plates, avec une caméra orthographique. J'ai assemblé la scène avec des modèles (voiture, arbres, collines, nuages, panneaux, écharpe, oiseaux) créés avec l'aide de l'IA à l'aide d'un script Python (`liberte_scene.py`, dans ce dossier) que j'ai exécuté dans Blender.

Le décor est fait de plusieurs couches (ciel, collines, arbres, route) qui défilent à des vitesses différentes, ce qui donne de la profondeur. La voiture reste au centre avec un léger rebond et ses roues tournent. Les arbres oscillent au vent par rafales, des traits de vent traversent l'écran, et la vitesse augmente au fil du film. À la fin, une deuxième caméra montre la voiture de derrière qui s'éloigne vers l'horizon.

![Ma scène vue par la caméra](captures/modelisation-vue-camera.jpg)

![Ma scène de face](captures/modelisation-vue-face.jpg)

![Ma scène de côté](captures/modelisation-vue-droite.jpg)

## Couleurs

Les couleurs changent pendant le film : elles sont ternes au début (gris-bleu, vert sombre) puis deviennent vives (ciel bleu, arbres verts, route bleutée comme le goudron) pour montrer le passage de l'enfermement à la liberté.

![Une image du rendu](captures/rendu-image-905.jpg)

## Audio

J'ai enregistré ma voix off phrase par phrase. Ensuite, dans un deuxième fichier Blender (montage vidéo), j'ai importé mon film sans son, puis j'ai placé la voix off aux bons moments avec le souffle de vent, la pluie, le moteur et les oiseaux. J'ai réglé les volumes avec des fondus pour que le vent monte au fil du film et que ma voix reste bien audible. Les sources de tous les sons sont dans [01-inspiration-recherche](../01-inspiration-recherche/README.md).

![Mon montage son dans Blender](captures/montage-son-debut.jpg)

![Mon montage son, vue de la fin](captures/montage-son-fin.jpg)

## Difficultés rencontrées

- Mon premier export n'a pas produit de fichier MP4 : les réglages de sortie vidéo n'étaient pas bons. J'ai dû vérifier l'onglet Sortie de Blender et refaire le rendu.
- Le rendu de l'animation prenait du temps (plusieurs minutes pour 1680 images).
- Je devais respecter la durée demandée : mon idée de départ était trop courte, j'ai donc allongé le film à environ 1 min 10.

## Export

Fichier final : `liberte.mp4`, 1920 × 1080 (16:9), 24 images/s, environ 1 min 10, MP4 (H.264, audio AAC), environ 10 Mo. Logiciel libre utilisé : Blender 5.2.

## Fichiers de ce dossier

- `liberte.mp4` : le film final *(à ajouter)*
- `liberte_scene.py` : le script qui construit la scène dans Blender
- `vignette.png` : l'image sur laquelle on clique pour lire le film
- `captures/` : mes captures d'écran de Blender
