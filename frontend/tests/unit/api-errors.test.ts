import { describe, expect, it } from "vitest";

import { ApiError, call } from "@/lib/api/errors";

const respond = (status: number, error?: unknown, data?: unknown) =>
  Promise.resolve({ response: new Response(null, { status }), error, data });

describe("call()", () => {
  it("returns data on success", async () => {
    await expect(call(respond(200, undefined, { ok: 1 }))).resolves.toEqual({ ok: 1 });
  });

  it("throws a typed error with the API's code, message and request id", async () => {
    const body = {
      error: {
        code: "booking_clash",
        message: "Clashes",
        details: { clashes: [{ type: "date" }] },
        request_id: "r1",
      },
    };
    const error = (await call(respond(409, body)).catch((e: unknown) => e)) as ApiError;
    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toBe(409);
    expect(error.code).toBe("booking_clash");
    expect(error.requestId).toBe("r1");
    expect(error.clashes()).toEqual([{ type: "date" }]);
  });

  it("maps validation details to fields", async () => {
    const body = {
      error: {
        code: "validation_error",
        message: "Some fields are invalid.",
        details: [{ field: "phone", message: "Value error, Enter a valid mobile number" }],
      },
    };
    const error = (await call(respond(422, body)).catch((e: unknown) => e)) as ApiError;
    expect(error.fieldErrors()).toEqual({ phone: "Enter a valid mobile number" });
  });

  it("reports network failures plainly", async () => {
    const error = (await call(Promise.reject(new TypeError("fetch failed"))).catch(
      (e: unknown) => e,
    )) as ApiError;
    expect(error.code).toBe("network_error");
    expect(error.status).toBe(0);
  });
});
