import { describe, expect, it } from "vitest";
import { ROOMS } from "./index";
describe("blend arena content capacity", () => {
  it.each(ROOMS)("keeps $name within one to four enemies", (room) => {
    expect(room.enemies.length).toBeGreaterThanOrEqual(1);
    expect(room.enemies.length).toBeLessThanOrEqual(4);
  });
});
