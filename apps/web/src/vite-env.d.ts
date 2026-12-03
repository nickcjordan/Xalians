/// <reference types="vite/client" />

// The Vite SVGR configuration exposes the CRA-compatible named component.
declare module "*.svg" {
  export const ReactComponent: import("react").FunctionComponent<
    import("react").SVGProps<SVGSVGElement> & { title?: string }
  >;
}
