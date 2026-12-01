# Les dents qui manquent

Un court-métrage de Noël de 25 secondes, sans paroles. Image calculée par du code Python dans Blender (Cycles),
musique jouée par des notes d'orchestre enregistrées du domaine public (VSCO 2 Community Edition, CC0) et par une boîte
à musique synthétisée, bruitages synthétisés.

> La nuit de Noël, une vieille boîte à musique joue *Stille Nacht*, mais trois dents de son peigne sont cassées : la
> mélodie trébuche à chaque trou. Une petite souris qui vit dans la boîte remplace les dents manquantes par ce qu'elle
> trouve : une aiguille de sapin, un brin de guirlande, un éclat de givre. La mélodie revient entière.

## Ce qui est « fait pour deux »

La mélodie et son silence. Chaque note manquante est un trou dans la musique **et** une dent absente qu'on voit.
On entend le trou avant de le voir ; on voit la réparation avant d'entendre la note revenir.

## La mélodie

*Stille Nacht* (Franz Xaver Gruber, 1818, domaine public), en sol majeur, mesure à 6/8, noire pointée = 60 :
une mesure dure 2 s.

| | mesures | notes | état |
|---|---|---|---|
| phrase 1 | 1-2 | sol. la sol **mi.** | le **mi** manque (dent cassée) : un petit « tk » sec à sa place |
| phrase 2 | 3-4 | sol. la sol **mi.** | même trou, la souris le remarque |
| finale | après réparation | ré' ré' **si.** **do'** do' sol. | le **si** et le **do'** étaient cassés aussi : ils reviennent |

Les trois dents cassées : **mi⁵**, **si⁴**, **do⁶**.

## Les plans (24 i/s, 600 images)

| plan | images | durée | ce qu'on voit | ce qu'on entend |
|---|---|---|---|---|
| 1. La boîte | 1-96 | 0-4 s | La nuit, une fenêtre givrée, la neige qui tombe. Sur une table, la vieille boîte à musique ouverte, éclairée par une bougie hors champ. Le sapin, flou, au fond. | La boîte joue la phrase 1 ; à la place du **mi**, un « tk ». |
| 2. Le trou | 97-192 | 4-8 s | Gros plan sur le peigne et le cylindre : les goupilles frappent les dents… et l'une tombe dans un vide. Derrière le cylindre, deux oreilles se dressent au moment du silence. | Phrase 2, même trou. |
| 3. La souris | 193-300 | 8-12,5 s | La souris grimpe sur le peigne, passe la patte dans les trois brèches. Le ressort se détend, la musique ralentit et s'arrête. Elle regarde autour d'elle : une aiguille de sapin sur la table. | La mécanique qui ralentit, le dernier clic du ressort, le silence de la pièce, le vent dehors. |
| 4. Les réparations | 301-456 | 12,5-19 s | Trois gestes rapides : l'aiguille de sapin coincée dans la première brèche (elle la pince : la note sonne), le brin de guirlande dans la deuxième, l'éclat de givre dans la troisième. | Trois notes qui reviennent une à une, de plus en plus sûres. Les cordes entrent doucement. |
| 5. Stille Nacht | 457-600 | 19-25 s | La souris tourne la clé de tout son corps. La boîte rejoue, complète. À chaque note, une lumière du sapin s'allume au fond. Plan large : la souris assise sur le bord du couvercle, yeux fermés, la queue enroulée ; la neige derrière la vitre. | La finale entière, la boîte à musique et l'orchestre ensemble, qui s'éteint sur la dernière note. |

## L'image

- **Lumière** : une seule source chaude (la bougie, hors champ à gauche), le bleu de la nuit par la fenêtre, les points
  dorés du sapin flous au fond. Le contraste froid/chaud porte l'émotion, comme la mélodie cassée puis entière.
- **Objectif** : macro, faible profondeur de champ ; la souris fait 6 cm, la caméra est à son échelle.
- **Matières** : noyer verni, laiton patiné, acier du peigne, velours vert du couvercle, fourrure grise de la souris,
  givre sur la vitre.

## La règle

Tout ce qu'on voit est construit par le code : géométrie, matières, fourrure, rig, animation, lumière.
Aucun modèle, texture, animation ou son téléchargé, à l'exception des notes d'orchestre CC0 (téléchargées par un script,
jamais commitées).
