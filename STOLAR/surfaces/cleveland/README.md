# Three objects with a second 3D model

The Cleveland Museum of Art publishes a separate model for each of these objects.
These are the only three objects in STOLAR 2.0.0 with a verified museum GLB.
We measured the centre of the visible surface in both models using the
[same protocol](../PROTOCOL.md). The museum models have their own geometry and
scale. None of the three has a labelled seat height in the catalogue.

| Museum object | STOLAR surface | Museum model surface | STOLAR minus museum model | Front overlap | Side overlap | Top overlap |
|---|---:|---:|---:|---:|---:|---:|
| [1983.33](https://clevelandart.org/art/1983.33) | 42.2 cm | 37.4 cm | +4.8 cm | 78.5% | 76.5% | 88.1% |
| [2006.138](https://clevelandart.org/art/2006.138) | 50.3 cm | 48.5 cm | +1.8 cm | 76.2% | 75.1% | 91.5% |
| [2024.140](https://clevelandart.org/art/2024.140) | 47.5 cm | 48.8 cm | −1.3 cm | 70.9% | 53.4% | 84.5% |

The ceremonial chair has the smallest height difference and the least profile
overlap. Look at the lower rails and the posts. A close height match on its own
says little about how well a model reproduces the rest of the chair.

## Reading the overlays

**Charcoal** shows both models, **orange** only STOLAR and **teal** only the museum
model. Read left to right for front (+Z), side (+X) and plan (+Y). All nine
squares cover 128 × 128 cm. One sample spans 4 mm.

### Prestige Chair · 1983.33

![Three views of the Prestige Chair. The top and sides of the back differ.](CMA-151452.png)

### Prestige stool (Kuo fo) · 2006.138

![Three views of the stool. Differences concentrate below the seat.](CMA-164629.png)

### Ceremonial Chair or Throne (citwamo ca mangu) · 2024.140

![Three views of the ceremonial chair. The lower frame differs in profile.](CMA-678264.png)

The two files retain their original axes, proportions and metre scale. We translate
each model to put its lowest vertex on the floor and centre its XZ bounds. We
apply no rotation, rescaling or registration to improve the match. Overlap is
the area of the silhouette intersection divided by the area of the union, sampled
at pixel centres. Differences may reflect pose, scale and choice of axes as well
as geometry. Both meshes are representations, and the museum files are the mobile
versions. Three cases cannot calibrate the whole collection.

[Results, SHA-256 digests and direct museum model links](cleveland.json).
The arrays `stolar_cm` and `museum_cm` give width, height and depth, in that order.
Museum objects and model sources courtesy of the Cleveland Museum of Art.
[Rights and credits](../../v2/TERMS.md).

## Reproduce

Start in the repository root with the [Python environment](../../../katalog/README.md)
and compiled raster library used for the [surface measurements](../README.md).
The three GLBs in the museum cache are downloaded directly from Cleveland and
checked against the recorded digests. Use a new output folder.

```sh
npm ci --prefix katalog
python -m katalog.fetch "$W" --input STOLAR/v2/catalogue.jsonl --museum-models --ids CMA-151452 CMA-164629 CMA-678264
python -m katalog.cleveland "$W/release" "$W" "$W/cleveland" --raster "$W/raster.so"
```
