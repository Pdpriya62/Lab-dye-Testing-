# Dye guide: demo dye bath and dataset

Which dye the team uses, how to dye small swatches with it, and how to turn every swatch into a labelled dataset row. Updated 2026-11-28: the dye is Kadam Pakka Rang on white cotton, and there is no pH sensor. The earlier plan (cold-brand reactive dye with soda ash and a PH-4502C probe) was dropped.

Method source: Kadam's own instructions ([Pakka Rang kit](https://kadamcolors.com/products/kadam-pakka-rang-kit-black), [DyFix sachet guide](https://kadamcolors.com/blogs/how-to/use-kadam-dyfix-sachet), [colour fixer](https://kadamcolors.com/pages/color-fixer)) and Flipkart seller answers. Their quantities differ slightly; the sachet packet wins if it disagrees. The Amazon product page was not readable (HTTP 503), so the sachet weight is not known: weigh one.

## 1. What we use

| Item | Detail |
|---|---|
| Dye | Kadam Fabric Dye, 10 shades combo: Lemon Yellow, Orange, True Red, Violet, Blue, Sky Blue, Mocha Brown, Liril Green, Baby Pink, Teal Green |
| Fixer | Kadam DyFix, 5 sachets (cationic after-rinse; stops colour bleeding) |
| Fabric | white 100 % cotton |
| Salt | common salt (cotton takes salt; vinegar is only for wool, silk, nylon) |

Kadam Pakka Rang is a household hot-water dye: 70-80 °C, salt, 25-30 min, then a DyFix rinse. It does not work on polyester, polyester blends, Lycra or spandex.

### Which shades to use
- These are premixed colours, not pure primaries: mixing them gives messy data. Use 3-4 single shades, e.g. True Red, Lemon Yellow, Blue, Teal Green.
- Blue and Violet may clip the TCS34725 blue channel (`CAL_B = 2.708`).
- Pale shades (Baby Pink, Sky Blue) give small ΔE steps the TCS may barely see.

## 2. Other things to have

| Item | Note |
|---|---|
| Steel bowl or small steel pot | dyeing only, never for food again |
| Measuring spoons (teaspoon) or a cough-syrup dosing cup | dyeing only; a 5-10 mL needle-free syringe from a medical store (about ₹5-10) is more accurate |
| Measuring jug, jars with lids | for the stock solutions |
| Cloth or coffee filter | strains undissolved dye specks |
| Tongs, nitrile gloves, dust mask | hot water and dye powder |
| Kitchen scale | weigh the swatches and one sachet |
| Iron | flatten swatches before measuring |

## 3. Fabric

- Check it is 100 % cotton with a burn test on a thread: cotton burns like paper and leaves soft grey ash; a hard bead means polyester.
- Pre-wash in hot water with detergent and rinse: new cloth carries starch or finish that causes patchy dyeing (false "uneven" in the levelness grid). Dye it while still wet.
- White cotton often has optical brightener: take the camera white reference and the `CAPTURE` target from the same roll.
- Cut all swatches from the same roll, same size, plus spares. Keep one undyed swatch (washed the same way) as the control.
- Cotton shrinks a little at 70-80 °C: iron flat before measuring; creases read as levelness errors.

### Swatch size
The box is 21 × 16 cm; the swatch must cover the camera view and the TCS box (about 6 cm).

| Camera | Camera height | Swatch |
|---|---|---|
| ESP32-CAM (current) | 8.5 cm (current box) | 18 × 10 cm |
| Pi v2, lens refocused | 8.5 cm | 18 × 10 cm |
| Pi v3 wide | 8.5 cm | 18 × 10 cm |
| Pi v3 standard | raised to about 12 cm | 22 × 12 cm |

An 18 × 10 cm cotton swatch weighs about 2-3 g. Details of the camera options in `edge_ai.md` section 1.

## 4. How to dye (one swatch, 250 mL bath)

A sachet is meant for 10-15 L (one T-shirt), so dose from a stock solution instead of weighing pinches.

1. **Pre-wash** the swatch, rinse, keep it wet. Weigh it dry first and write the weight down.
2. **Dye stock:** one dye sachet in 500 mL hot water (about 80 °C). Stir until dissolved, strain, label the jar. Shake before every use; use it the same day.
3. **Bath:** 250 mL water in a steel bowl, heated to about 75 °C. Put the DS18B20 in and send `BATH 75`. A small bath cools fast: keep it on low heat or stand the bowl in a pot of hot water.
4. **Salt:** about 1 g (a pinch, ~1/5 teaspoon). Stir.
5. **Dye:** 2 level teaspoons (10 mL) of stock. Stir. This is Kadam's own strength (one sachet in about 12 L).
6. **Dye the swatch:** squeeze it, push it under, 25-30 min at 70-80 °C. Stir every 2-3 min for even dyeing.
7. **Rinse** in cold water until it runs nearly clear.
8. **DyFix:** DyFix stock = one sachet in 500 mL water. Use 5 teaspoons (25 mL) in 250 mL room-temperature water (equals Kadam's 1 sachet per 5 L). Soak 15 min.
9. **Finish:** rinse, dry flat in the shade, iron, then measure the dry swatch on the same face every time.

Batch of 4 swatches: 1 L water, 4 g salt, 8 teaspoons (40 mL) of stock.

DyFix can shift the shade slightly: treat every swatch the same (all with DyFix), unless DyFix is the variable being tested.

### Before each swatch on the rig
```
ID S001
FABRIC cotton
DYE kadam_true_red
CONC 2
```
`CONC` is the dye dose in teaspoons of stock per 250 mL (firmware accepts 0-100). Write the unit in the lab notes.

## 5. Dataset plan

Change **one** thing per batch, keep the rest at the default. Each swatch is one row.

| Variable | Default | Values to try |
|---|---|---|
| Dye dose (tsp stock per 250 mL) | 2 | 1 (pale), 2, 4 (deep) |
| Salt | 1 g per 250 mL | 0, 0.5, 1, 2 g |
| Bath temperature | 75 °C | 50, 60, 75, 85 °C |
| Dyeing time | 25-30 min | 10, 20, 30, 45 min |
| DyFix | yes | yes, no |
| Shade | single | True Red, Lemon Yellow, Blue, Teal Green |

Log per swatch: swatch ID (QR), shade, dye dose, salt, DyFix yes/no, bath temperature curve (rig), time, dry swatch weight, TCS Lab, camera Lab, levelness, photo file. Measure TCS and camera Lab twice: wet (straight after the rinse, wrung the same way every time) and dry. The wet/dry pairs check the wet-to-dry model trained on `allbardata.csv` (`edge_ai.md` item 12).

Use the default swatch (2 tsp, 1 g salt, 75 °C, 30 min, DyFix) as the target standard: the other swatches give real ΔE values with known causes (too little dye, no salt, cold bath, short time, no fixer). That is the cause analysis the project claims.

About 4-5 batches of 4-5 swatches give 20-25 rows; repeat each condition twice for 40-50 rows.

## 6. Safety and disposal

- Water at 70-80 °C scalds. Use a stable pot, tongs and gloves.
- Wear gloves and a dust mask when opening the powder.
- Never use the bowl, spoons, jars or syringes for food again; label everything.
- Do not pour the dye bath into a kitchen sink. Use a separate drain or dilute heavily, following college lab rules.
- Keep the Pi camera, its ribbon cable (rated 80 °C) and the ESP32 away from the pot and its steam. Measure only dry swatches inside the box.
