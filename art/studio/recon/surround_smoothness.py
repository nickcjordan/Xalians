"""Quantify secondary slope lobes and periodic ring continuity in millimeters."""
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.signal import find_peaks, peak_widths


def slope_features(distance_mm, height_mm, crest_mm, sigma_mm=.35, prominence=.025):
    """A compact crest fall has one slope lobe; a shelf splits it into two.

    The 0.025 slope prominence is a 25 micrometer relief change per millimeter.
    One millimeter peak spacing rejects subvoxel facets without hiding the
    multi-millimeter shoulders. Endpoints and the natural crest minimum are
    excluded from local-extremum counts, while all raw values are retained.
    """
    x, h = np.asarray(distance_mm), np.asarray(height_mm)
    step = float(np.median(np.diff(x)))
    # Reflected endpoint padding invents a horizontal tangent at the held face.
    # Extrapolate its measured quadratic trend before smoothing/derivatives.
    padding = max(2, int(np.ceil(4*sigma_mm/step)))
    fit_count = min(len(x), max(5, round(2./step)))
    xp = np.concatenate([x[0]-np.arange(padding, 0, -1)*step, x, x[-1]+np.arange(1, padding+1)*step])
    left = np.polynomial.Polynomial.fit(x[:fit_count], h[:fit_count], 2)
    right = np.polynomial.Polynomial.fit(x[-fit_count:], h[-fit_count:], 2)
    padded = np.concatenate([left(xp[:padding]), h, right(xp[-padding:])])
    filtered = gaussian_filter1d(padded, sigma_mm/step)
    derivative = np.gradient(filtered, xp)
    curvature = np.gradient(derivative, xp)
    smoothed = filtered[padding:-padding]
    slope = derivative[padding:-padding]
    curvature = curvature[padding:-padding]
    crest_window = np.flatnonzero(np.abs(x-crest_mm) <= 1.)
    crest_index = crest_window[np.argmax(smoothed[crest_window])]
    keep = np.flatnonzero(x >= max(crest_mm, x[crest_index]))
    speed = np.abs(slope[keep])
    spacing = max(1, round(1./step))
    minima, props = find_peaks(-speed, prominence=prominence, distance=spacing)
    signed = slope[keep]
    same_sign = signed[props['left_bases']]*signed[props['right_bases']] > 0
    shelves, turns = minima[same_sign], minima[~same_sign]
    widths, _, lefts, rights = peak_widths(-speed, minima, rel_height=.5) if len(minima) else ([], [], [], [])
    candidates = []
    for j in np.flatnonzero(same_sign):
        li, ri = float(lefts[j]), float(rights[j])
        indices = np.concatenate([[li], np.arange(np.ceil(li), np.floor(ri)+1), [ri]])
        xx = np.interp(indices, np.arange(len(keep)), x[keep])
        vv = np.interp(indices, np.arange(len(keep)), speed)
        level = speed[minima[j]]+props['prominences'][j]
        candidates.append(dict(distanceMm=float(x[keep[minima[j]]]), widthMm=float(widths[j]*step),
            slopeDip=float(props['prominences'][j]), reliefMm=float(np.trapezoid(np.maximum(level-vv, 0.), xx)),
            intervalMm=[float(xx[0]), float(xx[-1])],
            signedSlopeAtShelf=float(signed[minima[j]])))
    maxima, _ = find_peaks(signed, prominence=prominence, distance=spacing)
    minimum_signed, _ = find_peaks(-signed, prominence=prominence, distance=spacing)
    extrema = sorted([(int(i), 'maximum') for i in maxima]+[(int(i), 'minimum') for i in minimum_signed])
    alternating = []
    for index, kind in extrema:
        if alternating and alternating[-1][1] == kind:
            old_index = alternating[-1][0]
            if (signed[index] > signed[old_index]) == (kind == 'maximum'):
                alternating[-1] = (index, kind)
        else:
            alternating.append((index, kind))
    extras = max(0, len(alternating)-1)
    pairs = extras//2
    return dict(slopeMinima=len(minima), inflectionPairs=pairs,
                shelfMinima=len(shelves), tangentCrossings=len(turns), unpairedInflections=extras % 2,
                allMagnitudeMinimaDistancesMm=x[keep[minima]].tolist(),
                shelfDistancesMm=x[keep[shelves]].tolist(), tangentCrossingDistancesMm=x[keep[turns]].tolist(),
                shelfProminences=props['prominences'][same_sign].tolist(),
                allMagnitudeMinimaProminences=props['prominences'].tolist(),
                shelfCandidates=candidates,
                inflections=[dict(distanceMm=float(x[keep[i]]), kind=kind, signedSlope=float(signed[i])) for i, kind in alternating],
                smoothedHeightMm=smoothed.tolist(), slope=slope.tolist(), curvaturePerMm=curvature.tolist())


def ring_second_differences(heights_mm):
    """Second angular differences on equally spaced, periodic radial sections."""
    heights = np.asarray(heights_mm)
    differences = np.roll(heights, 1, axis=0)-2*heights+np.roll(heights, -1, axis=0)
    return dict(maxSecondDifferenceMm=float(np.max(np.abs(differences))),
                perRingMaxMm=np.max(np.abs(differences), axis=0).tolist(),
                perAngleMaxMm=np.max(np.abs(differences), axis=1).tolist())


def coherent_shelves(rows, slope_dip=.03, width_mm=1., relief_mm=.15, band_mm=10.,
                     outer_margin_mm=.5, minimum_neighbors=3, angular_window=10., radial_window_mm=2.):
    """Physical-size and spatial-coherence filter calibrated on native 592.

    This counts radial section events. Neighboring events can describe one
    visible terrace. No angle or named anatomical region is excluded.
    """
    selected = [r for r in rows if r['sameSign'] and r['slopeDip'] >= slope_dip
                and r['halfWidthMm'] >= width_mm and r['integratedDeficitMm'] >= relief_mm
                and r['sMm'] <= min(r['outerEndMm']-outer_margin_mm, r['crestMm']+band_mm)]
    return [r for r in selected if sum(e['eye'] == r['eye']
            and abs((e['angle']-r['angle']+180.) % 360.-180.) <= angular_window
            and abs(e['sMm']-r['sMm']) < radial_window_mm for e in selected) >= minimum_neighbors]
