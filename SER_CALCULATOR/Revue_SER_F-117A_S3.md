# Revue des diagrammes SER – modèle F-117A, solveur S3 (PO-SBR + bords)

**Cas analysés :** S 2,765 GHz et Ku 14,000 GHz. Trois coupes : el = 0° (plan nez +Z / +X), az = 0°/180° (plan nez +Z / +Y), az = 90°/270° (plan +X / +Y).

**Précision :** les valeurs ont été lues sur les images, à environ ±3 dB près.

---

## 0. Relevé des niveaux

| Coupe / secteur | S 2,765 GHz | Ku 14 GHz |
|---|---|---|
| el = 0°, face (±30°) et arrière | ≈ −15 à −20 dBsm | ≈ −15 dBsm |
| el = 0°, travers (±90°) | ≈ +10 dBsm | ≈ +16 dBsm |
| el = 0°, lobage intermédiaire | −15 à 0 dBsm | −15 à 0 dBsm |
| az 0°/180°, vers +Y / −Y (dessus / dessous) | ≈ +40 dBsm | ≈ +40 dBsm |
| az 0°/180°, lobe vers 55–60° | ≈ +28 dBsm | ≈ +30 dBsm |
| Polarisation croisée HV | 10 à 20 dB sous HH/VV | idem |

---

## 1. Ce qui est cohérent

- **Le niveau moyen est presque identique en S et en Ku**, de face comme sur les flancs. Pour une cible facettée hors spéculaire, ce sont surtout les bords qui renvoient, et leur contribution dépend peu de la fréquence. C'est donc plausible.
- **Plan vertical (az 0°/180°)** : très forts spéculaires (environ +40 dBsm) quand on regarde vers +Y et vers −Y, c'est-à-dire l'extrados et l'intrados presque plans vus en incidence normale.
  - Le lobe vers 55–60° (environ +28 dBsm) correspond à des facettes avant du dos inclinées d'environ 30–35°.
  - Que le côté +Y soit plus fort que le côté −Y est cohérent avec un dos facetté et un ventre plat.
- **HH et VV se superposent sur les grands lobes**, ce qui est normal pour une réflexion spéculaire simple en PO.
- **Le HV reste 10 à 20 dB sous la co-polarisation**, ce qui est raisonnable : il vient des doubles rebonds, des bords et des facettes hors du plan.

---

## 2. Anomalies probables

### 2.a Le 3ᵉ plan (az 90°/270°) semble tourné de 90°

- **La silhouette** : dans le plan X-Y, on devrait voir l'avion de face, large en X (envergure environ 13 m) et peu haut en Y (environ 4 m). Le dessin est étroit et haut, donc l'envergure est tracée à la verticale.
- **Les directions communes ne concordent pas** avec les autres coupes :

| Direction | Autre plan | 3ᵉ plan, selon le titre | 3ᵉ plan, décalé de 90° |
|---|---|---|---|
| +X (travers) | ≈ +10 dBsm (plan 1, à 90°) | ≈ +30 dBsm (à 90°) | ≈ +7 dBsm (à 0°) |
| +Y (dessus) | ≈ +40 dBsm (plan 2, à 90°) | ≈ +7 dBsm (à 0°) | ≈ +30 dBsm (à 90°) |

- **Conclusion** : avec le décalage de 90°, tout concorde. Le titre dit « 90° = +X », mais les données comme la silhouette laissent penser que **0° = +X** dans ce plan. Il faut vérifier la convention d'angle ou d'étiquette de ce plan.
- **Test à ajouter** : comparer automatiquement σ(nez), σ(queue), σ(±X) et σ(±Y) entre les trois coupes, avec une convention de polarisation commune. Un écart de plus de quelques dB doit lever une alerte.

### 2.b Le pas angulaire est trop grossier, donc le lobage est replié

- **Lobage** : pour une cible de longueur D ≈ 20 m, la période des lobes est d'environ λ/(2D) :
  - S (λ = 0,108 m) : environ 0,15°
  - Ku (λ = 0,021 m) : environ 0,03°
- Avec un pas de l'ordre du degré, le « bruit » dense des courbes est un **repliement**, pas une structure physique.
- **Spéculaires** : leur largeur est d'environ λ/L, soit environ 0,3° en S et 0,1° en Ku. Ils sont donc mal échantillonnés.
- **Indice** : pour une plaque, σ ∝ f², donc le pic d'intrados devrait gagner environ 14 dB de S à Ku. Il reste pourtant vers +40 dBsm dans les deux bandes. Le tracé montre sans doute une valeur prise à côté du pic, pas le maximum.

### 2.c Les pics de bord d'attaque sont faibles ou absents

- **Ce qu'on attend** : avec une flèche de 67,5° et des bords alignés (planform alignment), le plan el = 0° devrait montrer des pics nets en HH aux normales des bords :
  - environ ±67,5° à l'avant ;
  - environ 112,5° et 247,5° à l'arrière.
- **Niveau attendu** : de l'ordre de L²/π, soit à peu près +10 à +15 dBsm, et peu dépendant de la fréquence.
- **Polarisation** : on devrait voir un fort écart HH/VV, puisque le champ E est parallèle au bord en H.
- **Observé** : seulement un lobe modeste vers 240°.
- **À vérifier** : le terme de bord (PTD/ILDC ou MEC : orientation des arêtes, angle intérieur du dièdre, polarisation), puis refaire un balayage fin autour de ces angles.

### 2.d Le pic au travers (±90°, el = 0°) est suspect

- **Attendu** : sur un F-117, les flancs et les dérives sont inclinés. Il ne devrait pas y avoir de spéculaire par le travers en el = 0°.
- **Observé** : le pic croît avec la fréquence (environ +6 dB de S à Ku).
- **Hypothèses** : une facette quasi verticale ou un dièdre dans le maillage, venant de faces internes, de normales inversées, de la fermeture du modèle ou de dérives mal inclinées.

### 2.e L'échelle radiale change entre les deux figures

- Le centre est à −50 dBsm en S et à −60 dBsm en Ku : la comparaison visuelle entre bandes est faussée.
- Fixer une échelle radiale commune à toutes les figures.

---

## 3. Interprétation des niveaux absolus

- **Hypothèses du calcul** : modèle en PEC, sans revêtement absorbant, sans grilles d'entrée d'air et sans verrière traitée.
- **Conséquence** : les −15 à −20 dBsm de face sont une **borne haute pour la forme seule**. Les chiffres non officiels qui circulent pour le vrai avion sont plus bas, car les revêtements y contribuent.
- **Pour quantifier l'écart** : appliquer au modèle une condition IBC ou un multicouche (εr*, μr*), par exemple la ligne « absorbant magnétique générique » de `Materiaux_SER.xlsx`.

---

## 4. Recommandations

1. **Corriger le repère du 3ᵉ plan**, puis ajouter le contrôle de cohérence entre coupes décrit au §2.a.
2. **Échantillonner selon la fréquence**, avec un pas Δθ ≤ λ/(4D) au minimum. Faire des balayages fins ciblés sur les spéculaires et les normales de bords.
3. **Tracer les statistiques plutôt que les échantillons bruts** : moyenne linéaire ou médiane glissante sur 5 à 10°, avec l'enveloppe des pics. Pour un modèle de détection, c'est σ moyen par secteur angulaire (frontal ±30°, latéral, arrière) qui compte.
4. **Valider le terme de bord** sur un cas canonique, par exemple une plaque mince en losange dont la solution analytique ou MoM est connue, en HH et en VV.
5. **Contrôler le maillage** : normales orientées vers l'extérieur, pas de faces internes, arêtes vives bien détectées.
6. **Uniformiser l'échelle radiale** des tracés entre bandes de fréquence.
