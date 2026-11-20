# Cars

A personal knowledge base about cars: one folder per car I own or study, plus notes from learning how cars work.

## Structure

```
Cars/
├── README.md            ← you are here
├── CLAUDE.md            ← how Claude should work in this repo
├── _template/           ← copy this to start a new car folder
├── learning/            ← general car knowledge (not tied to one car)
│   ├── README.md        ← learning path / topic roadmap
│   ├── glossary.md      ← terms explained in plain language
│   └── progress.md      ← what we've covered so far
├── tools/obd/           ← OBD tools shared by all cars (scan, logger, guided tests, dashboard)
└── EK Wagon/            ← Mitsubishi eK Wagon
```

The OBD tools work for any car. Each car's own numbers for them (idle spec, gear lever, has AC...) go in `<car>/car.json`, and their logs and test reports are saved in `<car>/obd/logs/`. Pick the car with `--car "EK Wagon"`.

## Adding a new car

```sh
cp -R _template "Car Name"
```

Then fill in `Car Name/README.md` (identity and specs) first, and `Car Name/car.json` before using the OBD tools (leave unknown values as `null`).

## Per-car folder layout

| File / folder    | What goes in it                                          |
|------------------|----------------------------------------------------------|
| `README.md`      | Identity (generation, chassis code, engine), specs, overview |
| `maintenance.md` | Dated service log: oil changes, repairs, parts replaced, cost |
| `parts.md`       | Part numbers, fluid specs, tyre sizes, bulbs, filters    |
| `notes.md`       | Issues, questions, things learned about this specific car |
| `car.json`       | This car's settings for the OBD tools (no VIN or plate)  |
| `obd/logs/`      | Logs, scans and guided-test reports from the OBD tools   |
| `docs/`          | Manuals, receipts, inspection reports (see privacy note) |
| `photos/`        | Photos of the car, damage, repairs, parts                |

## Privacy

If this repo is public, don't commit your full VIN or chassis number, number plate, registration papers, or receipts with your address on them. Keep those out of the repo or redact them first.
