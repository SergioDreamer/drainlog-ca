# Roadmap

Ideas, not promises. What people need from the data decides the order. To suggest something or to
work on an item, [open an issue](https://github.com/SergioDreamer/drainlog-ca/issues).

## Next

- **A one-command demo with made-up data,** so a newcomer can see a full comparison without waiting
  for PHAC to update its files.
- **Trace one value.** Follow one place, week and measure from the saved file to the line in the
  report (`drainlog trace`).

## Report

- Match observed changes with PHAC's own list of data changes, so a confirmed cause can be shown.
- Chart one series over time with its changes marked.
- Compare any two copies, not only neighbouring ones.
- Share a link that remembers the view and filters.
- Show the unit of the weekly average, once a PHAC source confirms it.
- Explain weekly averages that repeat across many places.
- Load each comparison on demand, so the page opens faster.
- Run the page's own check in CI, and write the page in the daily run.
- Shorten or retire the Markdown report.

## Data and collection

- Compare the trend file, if a reliable unique key can be proven.
- Warn when the private collector stops running.
- After a rejected download, send the validators of the last accepted file, not the rejected one.
- Publish the image for arm64 as well as amd64.

## If people ask for it

- A read-only API with CSV and JSON extracts.
- Different thresholds per virus measure or site.
- A French report.
- Examples for running Drainlog on Kubernetes or AWS. These would stay optional, in their own folder
  with their own README.

## Not planned

Forecasts, health advice, interpretation of virus levels, commercial use and other datasets.
