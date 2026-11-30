# Revue documentaire — Calcul de la SER de satellites convexes (section carrée ou circulaire) en bandes S et Ku

**Objet :** recenser les approches de calcul de la surface équivalente radar (SER) pour orienter une implémentation logicielle.

**Statut des références :** les ouvrages et articles classiques (§7.1 à 7.4) sont cités de mémoire et doivent être vérifiés (année, volume, pages) avant toute citation formelle. Les travaux récents (§7.5) ont été repérés par recherche web, d'après leurs résumés uniquement.

---

## 1. Hypothèses de cadrage

| Paramètre | Valeur retenue |
|---|---|
| Cibles | Corps convexes métalliques (conducteur parfait, PEC) : parallélépipède (1U = 10 cm, 3U = 10×10×30 cm, etc.) et cylindre fini (ordre de grandeur : a = 0,25 m, L = 1 m) |
| Appendices | Aucun : pas de panneau, pas de cavité, pas de dièdre concave |
| Bandes | S (≈ 2–4 GHz, λ ≈ 10 cm) et Ku (≈ 12–18 GHz, λ ≈ 2 cm) ; fréquences exactes à préciser selon le modèle de radar |
| Grandeur utile | SER monostatique σ(θ, φ, f, polarisation), tabulée en fonction de l'angle de vue |

**Conséquence majeure :** les cibles étant convexes, les **réflexions multiples sont négligeables**. Les méthodes de lancer de rayons multi-rebonds (SBR) ne sont pas nécessaires.

## 2. Régime de diffusion : le critère de choix

Le paramètre déterminant est kL = 2πL/λ, où L est la dimension caractéristique :

| kL | Régime | Méthodes adaptées |
|---|---|---|
| < 1 | Rayleigh | Approximation quasi-statique |
| ≈ 1 à 20 | Résonance | Méthodes exactes ou numériques (MoM) |
| > 20 | Optique | Méthodes asymptotiques (PO + correction d'arête) |

Application aux cibles :

| Cible | S (3 GHz) | Ku (13,5 GHz) |
|---|---|---|
| 1U (L = 0,1 m) | kL ≈ 6 → **résonance** | kL ≈ 28 → optique |
| 3U (L = 0,3 m) | kL ≈ 19 → limite | kL ≈ 85 → optique |
| Cylindre (L = 1 m) | kL ≈ 63 → optique | kL ≈ 280 → optique |

## 3. Approches recommandées (par ordre de priorité)

### 3.1 Optique physique avec facettes et intégration analytique (méthode de Gordon) — méthode principale en régime optique

- **Principe :** on remplace les courants de surface par leur approximation PO, J = 2 n̂ × Hⁱ sur les faces éclairées et 0 dans l'ombre. Sur une facette plane polygonale, l'intégrale de rayonnement se ramène à une somme sur les arêtes (Gordon, 1975). Ce calcul est exact pour une facette, rapide et sans maillage fin.
- **Domaine :** tous les cas en bande Ku ; cylindre et 3U en bande S.
- **Ombre :** pour un corps convexe, une face est éclairée si n̂ · k̂ⁱ < 0. Aucun test d'occultation n'est nécessaire.
- **Cylindre :** on facettise la surface latérale avec un pas angulaire tel que l'erreur de flèche reste inférieure à environ λ/16. On peut aussi utiliser directement la formule analytique de la PO pour le cylindre.
- **Limites :**
  - la PO surestime ou sous-estime la SER loin des directions spéculaires ;
  - elle donne la même réponse pour les deux polarisations (pas de distinction HH/VV) ;
  - elle ne prédit pas la polarisation croisée en monostatique.
  Ces limites justifient la correction du §3.2.
- **Implémentation de référence :** POFACETS (Chatzigeorgiadis & Jenn, 2004), un code MATLAB en PO sur facettes. Il sert de modèle d'algorithme et de référence de validation.

### 3.2 Correction de diffraction par les arêtes : PTD, ou courants équivalents (ECM/MEC)

- **Pourquoi :** loin des éclats spéculaires, la SER d'un parallélépipède est dominée par la diffraction aux arêtes (≈ L²/π par arête vue de front, soit environ −25 dBsm pour 10 cm). Pour le cylindre, ce sont les bords circulaires des fonds plats qui dominent aux angles obliques. Ce plancher fixe la **SER minimale**, qui dimensionne la détection.
- **Méthodes :**
  - PTD d'Ufimtsev : on ajoute au champ PO une contribution de courants de « frange » sur chaque arête ;
  - courants équivalents de Michaeli (MEC, 1984) : valides pour tout angle d'observation, ils évitent les singularités de la GTD.
- **Recommandation :** PO (Gordon) + MEC/PTD sur les 12 arêtes du parallélépipède, ou sur les 2 bords circulaires du cylindre. C'est le meilleur compromis entre précision et coût pour des corps convexes en régime optique.
- **À éviter : la GTD/UTD pure.** Elle est singulière aux caustiques, c'est-à-dire exactement dans les directions spéculaires utiles (incidence normale sur une face, incidence par le côté sur le cylindre).

### 3.3 Méthode des moments (MoM, EFIE ou CFIE, fonctions RWG) — référence exacte et cas en résonance

- **Obligatoire** pour les petits CubeSats en bande S, en régime de résonance, où la PO n'est pas fiable.
- **Coût :** pour un 1U en bande S avec un maillage à λ/10, il faut environ 10³ inconnues ; une résolution directe est triviale. Pour un 1U en bande Ku, il faut environ 3·10⁴ inconnues ; c'est faisable avec l'accélération MLFMA ou ACA.
- **Formulation :** préférer la **CFIE**, qui supprime les résonances internes parasites de l'EFIE et de la MFIE sur les corps fermés.
- **Second rôle :** générer la vérité terrain pour valider PO + MEC en bande Ku.
- **Outil libre :** Bempp-cl (Python, éléments de frontière, Maxwell) ; maillage avec Gmsh.

### 3.4 Méthodes non retenues pour ce cas

| Méthode | Raison de l'écarter |
|---|---|
| SBR | Sans intérêt pour des corps convexes (pas de rebonds multiples) ; coûteuse en bruit et en paramètres (densité de rayons) |
| FDTD / FEM | Utiles pour les matériaux hétérogènes ou absorbants ; surdimensionnées pour un PEC convexe, avec un coût volumique élevé en bande Ku. À garder seulement si des revêtements diélectriques doivent être modélisés |
| Modèles de substitution par apprentissage (CNN, GNN, PINN) | Intéressants pour l'optimisation de forme à grande échelle, mais inutiles ici : PO + MEC fournit déjà des tables en quelques secondes. Ils généralisent mal hors de leur distribution d'entraînement |
| NASA Size Estimation Model (SEM) | Modèle statistique calibré sur des débris en orientation aléatoire ; peu fiable pour des objets à faces planes et d'attitude connue |

## 4. Architecture de calcul suggérée

```
Géométrie paramétrique (parallélépipède a×b×c, cylindre a×L)
   │
   ├─► choix de la méthode selon kL et la bande
   │      kL < ~20  → MoM (CFIE, RWG)
   │      kL ≥ ~20  → PO-Gordon + MEC/PTD
   │
   ├─► table σ(θ, φ, f, pol) sur une grille d'angles de vue
   │      pas angulaire ≤ λ/(4·Lmax) rad pour résoudre les éclats
   │      (Ku, 30 cm → pas ≤ ~1°)
   │
   ├─► validation croisée MoM vs PO+MEC (Ku), formes canoniques vs analytique
   │
   └─► pour le suivi : angle de vue(t) obtenu par l'orbite (SGP4 ou propagation numérique)
       + hypothèse d'attitude → σ(t) attendue → bilan de détection
```

**Symétries à exploiter :** un parallélépipède possède 3 plans de symétrie (on ne calcule qu'1/8 de la sphère d'angles). Un cylindre est de révolution (la table ne dépend que de θ).

## 5. Formules de contrôle (régime optique, PEC)

| Cas | σ | Dépendance en λ |
|---|---|---|
| Sphère de rayon a (ka ≫ 1) | πa² | λ⁰ |
| Plaque rectangulaire a×b, incidence normale | 4π(ab)²/λ² | λ⁻² |
| Plaque rectangulaire, hors incidence normale (PO, plan principal) | 4π(ab/λ)² · [sinc(ka sinθ) · cosθ]² | — |
| Arête droite de longueur L vue de front | ≈ L²/π | λ⁰ |
| Cylindre a×L vu par le côté | 2πaL²/λ | λ⁻¹ |
| Disque (fond plat) de rayon a, incidence axiale | 4π³a⁴/λ² | λ⁻² |
| Largeur angulaire d'un éclat spéculaire | ≈ λ/L rad | — |

Ici sinc(x) = sin(x)/x.

**Discriminant de forme entre les deux bandes**, en régime optique : rapport σ_Ku/σ_S ≈ +13 dB pour une face plane, +6,5 dB pour un cylindre vu par le côté, 0 dB pour une arête ou une sphère. Ces valeurs sont calculées pour 13,5 et 3 GHz ; à recalculer avec les fréquences réelles.

## 6. Cas de validation recommandés

1. **Sphère PEC :** solution exacte de Mie (Bohren & Huffman), qui valide la chaîne MoM sur tous les régimes.
2. **Plaque carrée :** mesures et GTD de Ross (1966), qui valident PO et la correction d'arête, y compris la différence entre polarisations HH et VV hors incidence normale.
3. **Cube et cylindre fini :** comparaison MoM / PO + MEC en bande Ku, avec un objectif d'écart inférieur à 1 dB autour des éclats et d'environ 3 dB dans les zones dominées par les arêtes.
4. **Cibles de référence EMCC** (Woo et al., 1993), dont le plat ogival et l'amande NASA : utiles pour tester la robustesse du code au-delà des formes simples.

## 7. Références

### 7.1 Ouvrages de référence
- E. F. Knott, J. F. Shaeffer, M. T. Tuley, *Radar Cross Section*, 2ᵉ éd., Artech House, 1993 ; réédition SciTech, 2004. **Ouvrage central** : formules canoniques, PO, PTD, mesures.
- G. T. Ruck, D. E. Barrick, W. D. Stuart, C. K. Krichbaum, *Radar Cross Section Handbook*, Plenum, 1970. Solutions pour les formes canoniques (cylindre fini, disque, plaque).
- P. Ya. Ufimtsev, *Fundamentals of the Physical Theory of Diffraction*, Wiley/IEEE Press, 2007.
- C. A. Balanis, *Advanced Engineering Electromagnetics*, 2ᵉ éd., Wiley, 2012 (chapitres sur la diffusion, la PO et la GTD/UTD).
- C. F. Bohren, D. R. Huffman, *Absorption and Scattering of Light by Small Particles*, Wiley, 1983 (théorie de Mie).
- W. C. Gibson, *The Method of Moments in Electromagnetics*, CRC Press (implémentation pratique de la MoM avec RWG).

### 7.2 Optique physique et diffraction
- W. B. Gordon, « Far-field approximations to the Kirchhoff–Helmholtz representations of scattered fields », *IEEE Trans. Antennas Propag.*, vol. 23, n° 4, 1975. **Intégrale PO analytique sur facette.**
- R. A. Ross, « Radar cross section of rectangular flat plates as a function of aspect angle », *IEEE Trans. Antennas Propag.*, vol. 14, n° 3, 1966.
- A. Michaeli, « Equivalent edge currents for arbitrary aspects of observation », *IEEE Trans. Antennas Propag.*, vol. 32, n° 3, 1984.
- K. M. Mitzner, *Incremental Length Diffraction Coefficients*, rapport technique AFAL-TR-73-296, Northrop, 1974.
- J. B. Keller, « Geometrical theory of diffraction », *J. Opt. Soc. Am.*, vol. 52, 1962.
- R. G. Kouyoumjian, P. H. Pathak, « A uniform geometrical theory of diffraction for an edge in a perfectly conducting surface », *Proc. IEEE*, vol. 62, 1974.
- F. Chatzigeorgiadis, D. C. Jenn, « A MATLAB physical-optics RCS prediction code », *IEEE Antennas Propag. Mag.*, 2004 (POFACETS).

### 7.3 Méthodes numériques exactes
- R. F. Harrington, *Field Computation by Moment Methods*, Macmillan, 1968.
- S. M. Rao, D. R. Wilton, A. W. Glisson, « Electromagnetic scattering by surfaces of arbitrary shape », *IEEE Trans. Antennas Propag.*, vol. 30, n° 3, 1982 (fonctions RWG).
- J. Song, C.-C. Lu, W. C. Chew, « Multilevel fast multipole algorithm for electromagnetic scattering by large complex objects », *IEEE Trans. Antennas Propag.*, vol. 45, n° 10, 1997.
- T. Betcke, M. W. Scroggs, « Bempp-cl: a fast Python based just-in-time compiling boundary element library », *J. Open Source Software*, 2021.
- A. C. Woo, H. T. G. Wang, M. J. Schuh, M. L. Sanders, « Benchmark radar targets for the validation of computational electromagnetics programs », *IEEE Antennas Propag. Mag.*, vol. 35, n° 1, 1993.

### 7.4 Suivi et statistique de détection
- P. Swerling, « Probability of detection for fluctuating targets », *IRE Trans. Inf. Theory*, vol. 6, 1960.
- Y. Bar-Shalom, X. R. Li, T. Kirubarajan, *Estimation with Applications to Tracking and Navigation*, Wiley, 2001.
- D. A. Vallado, *Fundamentals of Astrodynamics and Applications*, 4ᵉ éd., Microcosm, 2013 (SGP4, détermination d'orbite).

### 7.5 Travaux récents (repérés par recherche web, résumés uniquement)
- SBR accéléré sur GPU : Xu et al., OptiX et cœurs RT, *PLOS ONE*, 2021 — https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8232448/ ; BVH pour la SER monostatique, arXiv 2604.09243 — https://arxiv.org/html/2604.09243v1. *(Hors périmètre ici, mais utile si des cibles concaves apparaissent.)*
- U-PINet, réseau physique contraint par l'EFIE pour la SER 3D de cibles PEC, arXiv 2508.03774 — https://arxiv.org/html/2508.03774v2. *(Piste pour des modèles de substitution, non prioritaire.)*

## 8. Synthèse en une ligne par bande

- **Bande Ku, toutes cibles :** PO par facettes (Gordon) + correction d'arête MEC/PTD ; validation ponctuelle par MoM avec MLFMA.
- **Bande S, cylindre et 3U :** PO + MEC acceptable, à valider par MoM.
- **Bande S, 1U et petits objets :** MoM (CFIE, RWG) obligatoire.
- **Toutes bandes :** tables σ(angle de vue) exploitant les symétries ; la SER minimale (arêtes) dimensionne la détection ; utiliser une table propre à chaque bande.
