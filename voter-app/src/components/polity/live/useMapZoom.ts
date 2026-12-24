import { useCallback, useEffect, useRef, useState } from 'react';
import { select, zoom, zoomIdentity, zoomTransform, type ZoomBehavior } from 'd3';
import { LIVE_HEIGHT, LIVE_WIDTH, type Point } from '../../../lib/polity/live';

const MAX_ZOOM = 12;
/** Zooming out as often as in lands a rounding error above 1: that is the whole map too. */
const isZoomed = (view: { k: number }) => view.k > 1.001;
/** The most one turn of the wheel zooms, as a power of two: a mouse turns in large steps. */
const WHEEL_STEP = 0.5;
/** How far, in pixels, a click may slip before it is a drag. */
const CLICK_SLIP = 4;

/** What starts a gesture: scrolling the page over the map, by wheel or finger, stays scrolling. */
function startsGesture(this: SVGSVGElement, event: MouseEvent | TouchEvent | WheelEvent) {
  if (event.type === 'wheel') return event.ctrlKey || event.metaKey;
  if ('touches' in event) return event.touches.length > 1 || isZoomed(zoomTransform(this));
  return !event.ctrlKey && event.button === 0;
}

/** Zooming and panning the public map, in the map's own units. */
export function useMapZoom() {
  const svg = useRef<SVGSVGElement>(null);
  const behavior = useRef<ZoomBehavior<SVGSVGElement, unknown> | null>(null);
  const [view, setView] = useState(zoomIdentity);

  useEffect(() => {
    const element = svg.current;
    if (!element) return undefined;
    const box: [[number, number], [number, number]] = [
      [0, 0],
      [LIVE_WIDTH, LIVE_HEIGHT],
    ];
    const zooming = zoom<SVGSVGElement, unknown>()
      .extent(box)
      .translateExtent(box)
      .scaleExtent([1, MAX_ZOOM])
      .filter(startsGesture)
      .clickDistance(CLICK_SLIP)
      .wheelDelta((event: WheelEvent) =>
        Math.min(Math.max(-event.deltaY * 0.02, -WHEEL_STEP), WHEEL_STEP)
      )
      .on('zoom', (event: { transform: typeof zoomIdentity }) => setView(event.transform));
    behavior.current = zooming;
    const selection = select(element).call(zooming);
    // At its limits d3 lets the wheel go, and the browser would zoom the whole page instead.
    const keepWheel = (event: WheelEvent) => {
      if (event.ctrlKey || event.metaKey) event.preventDefault();
    };
    element.addEventListener('wheel', keepWheel, { passive: false });
    return () => {
      selection.on('.zoom', null);
      element.removeEventListener('wheel', keepWheel);
    };
  }, []);

  const zoomBy = useCallback((factor: number) => {
    if (svg.current && behavior.current) behavior.current.scaleBy(select(svg.current), factor);
  }, []);
  const reset = useCallback(() => {
    if (svg.current && behavior.current)
      behavior.current.transform(select(svg.current), zoomIdentity);
  }, []);
  /** Brings a point to the middle, as far as the map's edges allow. */
  const centre = useCallback(([x, y]: Point) => {
    if (svg.current && behavior.current) behavior.current.translateTo(select(svg.current), x, y);
  }, []);

  return { svg, view, zoomBy, reset, centre, zoomed: isZoomed(view), atMost: view.k >= MAX_ZOOM };
}
