# Compare four chairs

The Swan and Scandia Jr. differ in overall height by just **2 mm**. The Swan is **27.43 cm wider**. The catalogue lets you check how measurements like these relate to a chair’s shape.

[Download the compact ZIP](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/stolar-compact.zip), extract `stolar.html` and open it in a recent browser. For offline 3D, extract [the full gallery](https://github.com/lukketsvane/stolar-db/archive/refs/tags/stolar-v2.0.0-gallery.zip) and open `index.html`.

1. Choose **EN** for English or **NN** for Nynorsk. Select **Compare** on two to four chairs. You can search for the next ID without losing the chairs you have selected.
2. Open **Compare** at the bottom of the screen. In the single HTML file, select **Load 3D** to retrieve the models from GitHub. Drag to turn all chairs together. On a narrow screen, use the arrows to move between columns.
3. Select **Overlay silhouettes** to line up the profiles. Choose front, side or top and toggle the chairs by name. You can use this view without an internet connection in both editions.

![The Swan, a walnut chair, Scandia Jr. and a Tessa T4 shown from the front on one scale](compare.png)

To repeat the example, add this fragment to the end of the gallery address and press Enter.

```text
#lang=en&compare=O144553,RM-20054829,NMK.2018.0423,MV-1302145
```

## Read the silhouettes

Each grid square in this example is 10 × 10 cm. In the front and side views, all chairs start at floor level. In the top view, the zero line passes through the centre of each model’s bounding box. The scale stays fixed when you hide a chair or change the view.

![The same four silhouettes overlaid on a centimetre grid. The walnut chair is tallest and Scandia Jr. has the narrowest profile.](silhouettes.png)

The numbers on the right measure projected area. A point where a leg obscures a rail counts once. Open areas between the bars of a backrest count as gaps. These estimates depend on the AI reconstruction and the pixel grid. They do not measure surface area, seating space or the amount of material in a chair.

## Sources

The screenshots show STOLAR reconstructions derived from the photographs credited below. The models are fitted to the published dimensions. Height × width × depth is given in centimetres.

| Chair and collection record | Dimensions | Reference photograph and terms |
|---|---|---|
| [The Swan](https://collections.vam.ac.uk/item/O144553/) | 76.2 × 74.93 × 66.04 | [© Victoria and Albert Museum, London](https://www.vam.ac.uk/info/va-websites-terms-conditions) |
| [Stoel van notenhout](https://www.rijksmuseum.nl/nl/collectie/object/BK-1977-127--f7569f9370962fd9f2e839e2a7517007) | 106 × 55 × 59 | Rijksmuseum, Amsterdam · [Public Domain Mark](https://creativecommons.org/publicdomain/mark/1.0/) |
| [Scandia Jr.](https://www.nasjonalmuseet.no/samlingen/objekt/NMK.2018.0423) | 76 × 47.5 × 56 | [Nasjonalmuseet/Annar Bjørgli](https://www.nasjonalmuseet.no/samlingen/) |
| [Tessa T4](https://collections.museumsvictoria.com.au/items/1302145) | 80 × 76 × 80 | © Museums Victoria · Photograph by Jennifer McNair · Designer credited as Fred Lowan in the [image record](../data/museums-victoria/README.md) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |

[Get models for a selection](../CLIENT.md#get-the-chairs-you-selected-in-the-gallery) · [Field definitions](../../STOLAR/v2/FIELDS.md) · [Rights and credits](../../STOLAR/v2/TERMS.md)
