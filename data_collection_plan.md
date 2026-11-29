# Data collection plan: real lab-dip data from Bengaluru textile units

Short-time plan (about 1 week). Goal: replace the synthetic dataset with real, labelled lab-dip data for the edge AI models, and get paired swatches to calibrate the TCS34725 and the Pi camera.

Focus on **one fabric + one dye class** (best: cotton + reactive dyes). Mixing everything gives too little data per group.

## 1. What we need (in priority order)

| Priority | Item | Why | Minimum |
|---|---|---|---|
| 1 | **Physical swatches with their spectrophotometer readings** (standard + accepted + rejected dips) | Paired data: our sensor vs their spectro. Calibrates TCS and camera. Most valuable item. | 30-50 swatches |
| 2 | **Old lab-dip records** (Excel, paper register, or spectro software export: Datacolor / X-Rite) | Hundreds of rows quickly for ΔE prediction and cause analysis | 100-300 dips |
| 3 | **Defective samples** (uneven, stain, crease, shade bar) | Training photos for the defect classifier | 100-200 photos per defect type (we photograph them) |
| 4 | **Their pass rules** | Which ΔE formula (CMC 2:1 or CIEDE2000), which light (D65, TL84, A), tolerance per buyer | one conversation |
| 5 | **Live readings during the visit** (the rig stays with us) | If a dip is running while we are there, log bath temperature and photos next to their normal work | whatever runs during the visit (nice to have) |

### Fields per lab dip (one row each)
Fill what they have. Blank is fine; never guess.

```
dip_id,date,attempt_no,fibre,gsm,construction,pretreatment,dyes,dye_pct_owf,salt_gpl,alkali_gpl,auxiliaries,liquor_ratio,bath_setpoint_c,hold_min,ph_start,ph_end,room_temp_c,humidity_pct,machine,std_L,std_a,std_b,dip_L,dip_a,dip_b,deltaE,deltaE_formula,illuminant,pass_fail,visual_comment,correction_next
```

Recipes are trade secrets: offer to store dye names as codes (Dye A, Dye B) and drop buyer names.

## 2. Who to target in Bengaluru (easiest first)

Verify each address and contact person by phone before travelling.

| # | Where | Type | What to get there | Effort |
|---|---|---|---|---|
| 1 | **SKSJTI** (Sri Krishnarajendra Silver Jubilee Technological Institute), K.R. Circle | Govt college, textile and silk technology departments | Dyed swatches, spectro access, faculty introductions to industry | Low: college-to-college |
| 2 | **Central Silk Technological Research Institute (CSTRI)**, Central Silk Board, BTM Layout | Research institute, silk dyeing lab | Silk dye records, swatches, spectro readings | Low-medium: needs a letter |
| 3 | **Weavers' Service Centre, Bengaluru** | Govt design and dyeing support centre | Dyeing samples, contacts of small dyers | Low-medium |
| 4 | **Dye and chemical dealers, Chickpet / Avenue Road area** | Suppliers | Names and numbers of small dyeing units they supply | Low: shortcut to many small units |
| 5 | **Peenya Industrial Area** | Small processing and garment units | Lab-dip records, rejected dips | Medium: cold visits |
| 6 | **Bommanahalli / Hosur Road, Mysore Road** | Garment exporters with in-house or buying-house QC labs | Spectro data, buyer tolerances | Medium-high: larger firms, more approvals |
| 7 | **Doddaballapur** (~40 km) | Powerloom and dyeing cluster | Many small dyers in one place | High: travel day |

If time is very short: do 1, 2 and 4 only. 1 and 2 already have spectrophotometers and dyed swatches; 4 gives you small-unit contacts by phone.

## 3. How to approach them

### Before
- Get a **college letter** from the guide/HOD: project title, student names, purpose (academic), data use (anonymised, not shared).
- Print a **one-page consent form**: what we collect, that names and recipes stay private, that they can withdraw, a signature line.
- Carry: the rig (or photos/video of it), a phone with the app, zip bags and labels for swatches, a pen-drive for files.

### First contact (call or WhatsApp)
> Hello, we are final-year students from [college], working on a low-cost IoT system that checks lab-dip shade and dye-bath conditions. Could we visit for 30 minutes? We would like to measure some of your lab dips and standards with our device and compare them with your spectrophotometer. All data stays anonymous, and we will share our results with you for free.

### At the visit (30-45 min)
1. Show the rig working (2 min).
2. Ask for item 1 first (swatches + spectro readings). Measure them on the spot with the rig and the camera; write the swatch ID on each bag.
3. Ask for item 2 (old records). Photograph paper registers if they cannot send files.
4. Ask the pass-rule questions (item 4).
5. If a dip is running, log it live with the rig while you are there (item 5). Take the rig back with you.
6. Get the consent form signed.

### Give something back
A short report: how our sensor compared with their spectro, plus their own pass/fail statistics. Small units say yes more often when they get something useful.

## 4. One-week schedule

| Day | Task |
|---|---|
| 1 | College letter, consent form, call SKSJTI, CSTRI, Weavers' Service Centre; visit Chickpet dealers for small-unit contacts |
| 2 | Visit SKSJTI: swatches + spectro readings |
| 3 | Visit CSTRI or Weavers' Service Centre |
| 4 | 1-2 small units from the dealer contacts (Peenya) |
| 5 | Enter all data into the CSV above, photograph all swatches in the Pi camera box, back up everything |

## 5. Checks before leaving each site
- Every swatch bag has an ID that matches a CSV row.
- Each spectro reading notes the illuminant and the ΔE formula.
- Consent form signed.
- Files copied to two places (laptop + pen-drive or cloud).
