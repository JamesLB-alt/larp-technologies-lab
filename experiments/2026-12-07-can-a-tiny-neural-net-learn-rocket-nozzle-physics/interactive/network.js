// The experiment's trained network, running in the browser from its exported weights (surrogate.json).
export function makeNetwork(json) {
  const act = json.activation === "tanh" ? Math.tanh : (v) => Math.max(v, 0);
  const { layers, x_mean: xm, x_std: xs, y_mean: ym, y_std: ys } = json;
  return {
    predict(log10eps, altKm) {
      let h = [(log10eps - xm[0]) / xs[0], (altKm - xm[1]) / xs[1]];
      layers.forEach(({ W, b }, li) => {
        h = W.map((row, o) => {
          let s = b[o];
          for (let i = 0; i < row.length; i++) s += row[i] * h[i];
          return li < layers.length - 1 ? act(s) : s;
        });
      });
      return h[0] * ys + ym;
    },
  };
}

// The altitude ranges the experiment trained and tested on, read from results.json.
// Throws if they are missing, so the page falls back to the static write-up instead of guessing.
export function altitudeRanges(results) {
  const train = results?.config?.train_alt_km, extrap = results?.config?.extrap_alt_km;
  if (!Array.isArray(train) || !Array.isArray(extrap)) throw new Error("results.json is missing train_alt_km / extrap_alt_km");
  return { trainTop: train[1], top: extrap[1] };
}
