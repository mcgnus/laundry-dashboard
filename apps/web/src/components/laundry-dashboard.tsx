import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import type { FormEvent } from "react";

import {
  collectLaundryCycle,
  createBasket,
  createLaundryOption,
  laundryState,
  startLaundryCycle,
  updateBasket,
  updateWasher,
} from "@/api/generated";
import type {
  BasketCreate,
  BasketResponse,
  CycleCreate,
  OptionCreate,
} from "@/api/generated";
import { unwrap } from "@/api/unwrap";
import { useAppName } from "@/app-name";

const SEASONS: CycleCreate["season"][] = [
  "spring",
  "summer",
  "autumn",
  "winter",
];

const inputClass =
  "rounded border border-gray-300 bg-white px-3 py-2 text-sm";
const buttonClass =
  "rounded bg-gray-900 px-3 py-2 text-sm text-white disabled:opacity-50";

const formatDate = (value: string) => new Date(value).toLocaleString();

const toDateTimeLocal = (date: Date) => {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 16);
};

type BasketUpdateInput = {
  status?: string;
  location?: string;
};

type BasketCardProps = {
  basket: BasketResponse;
  basketStatusOptions: string[];
  locationOptions: string[];
  pending: boolean;
  onUpdate: (id: number, changes: BasketUpdateInput) => void;
  onStart: (input: {
    basketId: number;
    season: CycleCreate["season"];
    hungUpAt: string;
  }) => void;
  onCollect: (cycleId: number) => void;
};

const BasketCard = ({
  basket,
  basketStatusOptions,
  locationOptions,
  pending,
  onUpdate,
  onStart,
  onCollect,
}: BasketCardProps) => {
  const [season, setSeason] = useState<CycleCreate["season"]>("spring");
  const [hungUpAt, setHungUpAt] = useState(() =>
    toDateTimeLocal(new Date())
  );
  const cycle = basket.active_cycle;

  const start = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    onStart({
      basketId: basket.id,
      season,
      hungUpAt: new Date(hungUpAt).toISOString(),
    });
  };

  return (
    <article className="flex flex-col gap-4 rounded-lg border border-gray-200 p-4">
      <h3 className="text-lg font-semibold">{basket.name}</h3>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="flex flex-col gap-1 text-sm">
          Status
          <select
            className={inputClass}
            value={basket.status}
            disabled={pending}
            onChange={(event) =>
              onUpdate(basket.id, { status: event.target.value })
            }
          >
            {basketStatusOptions.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1 text-sm">
          Location
          <select
            className={inputClass}
            value={basket.location}
            disabled={pending}
            onChange={(event) =>
              onUpdate(basket.id, { location: event.target.value })
            }
          >
            {locationOptions.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>
        </label>
      </div>
      {cycle ? (
        <div className="flex flex-col gap-2 text-sm">
          <p>Hung up: {formatDate(cycle.hung_up_at)}</p>
          {cycle.estimated_collection_at ? (
            <p>
              Estimated collection: {formatDate(cycle.estimated_collection_at)} (
              {cycle.collection_status})
            </p>
          ) : (
            <p>Not enough history to estimate collection yet.</p>
          )}
          <button
            type="button"
            className={buttonClass}
            disabled={pending}
            onClick={() => onCollect(cycle.id)}
          >
            Mark collected now
          </button>
        </div>
      ) : (
        <form className="flex flex-col gap-3" onSubmit={start}>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="flex flex-col gap-1 text-sm">
              Season
              <select
                className={inputClass}
                value={season}
                onChange={(event) =>
                  setSeason(event.target.value as CycleCreate["season"])
                }
              >
                {SEASONS.map((option) => (
                  <option key={option} value={option}>
                    {option}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1 text-sm">
              Hung up at
              <input
                className={inputClass}
                type="datetime-local"
                required
                value={hungUpAt}
                onChange={(event) => setHungUpAt(event.target.value)}
              />
            </label>
          </div>
          <button type="submit" className={buttonClass} disabled={pending}>
            Hang up laundry
          </button>
        </form>
      )}
    </article>
  );
};

export const LaundryDashboard = () => {
  const appName = useAppName();
  const queryClient = useQueryClient();
  const query = useQuery({
    queryKey: ["laundry"],
    queryFn: () => unwrap(laundryState({ throwOnError: true })),
  });
  const invalidate = () =>
    queryClient.invalidateQueries({ queryKey: ["laundry"] });

  const washerMutation = useMutation({
    mutationFn: (status: string) =>
      unwrap(updateWasher({ body: { status }, throwOnError: true })),
    onSuccess: invalidate,
  });
  const optionMutation = useMutation({
    mutationFn: (input: OptionCreate) =>
      unwrap(createLaundryOption({ body: input, throwOnError: true })),
    onSuccess: invalidate,
  });
  const createBasketMutation = useMutation({
    mutationFn: (input: BasketCreate) =>
      unwrap(createBasket({ body: input, throwOnError: true })),
    onSuccess: invalidate,
  });
  const updateBasketMutation = useMutation({
    mutationFn: ({ id, changes }: { id: number; changes: BasketUpdateInput }) =>
      unwrap(
        updateBasket({
          path: { basket_id: id },
          body: changes,
          throwOnError: true,
        })
      ),
    onSuccess: invalidate,
  });
  const startCycleMutation = useMutation({
    mutationFn: (input: {
      basketId: number;
      season: CycleCreate["season"];
      hungUpAt: string;
    }) =>
      unwrap(
        startLaundryCycle({
          body: {
            basket_id: input.basketId,
            season: input.season,
            hung_up_at: input.hungUpAt,
          },
          throwOnError: true,
        })
      ),
    onSuccess: invalidate,
  });
  const collectCycleMutation = useMutation({
    mutationFn: (cycleId: number) =>
      unwrap(
        collectLaundryCycle({
          path: { cycle_id: cycleId },
          body: { collected_at: new Date().toISOString() },
          throwOnError: true,
        })
      ),
    onSuccess: invalidate,
  });

  if (query.isLoading) {
    return <main className="p-8">Loading laundry dashboard…</main>;
  }

  if (query.error) {
    return <main className="p-8">Error: {query.error.message}</main>;
  }

  const data = query.data;
  if (!data) {
    return null;
  }

  const mutationError =
    washerMutation.error ??
    optionMutation.error ??
    createBasketMutation.error ??
    updateBasketMutation.error ??
    startCycleMutation.error ??
    collectCycleMutation.error;
  const basketsPending =
    updateBasketMutation.isPending ||
    startCycleMutation.isPending ||
    collectCycleMutation.isPending;

  const addOption = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    optionMutation.mutate({
      kind: String(values.get("kind")) as OptionCreate["kind"],
      name: String(values.get("name")),
    });
    form.reset();
  };

  const addBasket = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    createBasketMutation.mutate({
      name: String(values.get("name")),
      status: String(values.get("status")),
      location: String(values.get("location")),
    });
    form.reset();
  };

  return (
    <main className="mx-auto flex max-w-4xl flex-col gap-6 p-6">
      <header>
        <h1 className="text-3xl font-semibold">{appName}</h1>
        <p className="text-sm text-gray-600">
          Track the washer, baskets, and attic collection estimates.
        </p>
      </header>
      {mutationError ? (
        <p role="alert" className="text-sm text-red-700">
          {mutationError.message}
        </p>
      ) : null}
      <section className="flex flex-col gap-3 rounded-lg border border-gray-200 p-4">
        <h2 className="text-xl font-semibold">Washing machine</h2>
        <label className="flex max-w-sm flex-col gap-1 text-sm">
          Status
          <select
            className={inputClass}
            value={data.washer_status}
            disabled={washerMutation.isPending}
            onChange={(event) => washerMutation.mutate(event.target.value)}
          >
            {data.washer_status_options.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>
        </label>
      </section>
      <section className="flex flex-col gap-3 rounded-lg border border-gray-200 p-4">
        <h2 className="text-xl font-semibold">Add a status or location</h2>
        <form className="flex flex-col gap-3 sm:flex-row" onSubmit={addOption}>
          <label className="flex flex-col gap-1 text-sm">
            Kind
            <select name="kind" className={inputClass} defaultValue="washer_status">
              <option value="washer_status">Washer status</option>
              <option value="basket_status">Basket status</option>
              <option value="location">Location</option>
            </select>
          </label>
          <label className="flex flex-1 flex-col gap-1 text-sm">
            Name
            <input
              name="name"
              className={inputClass}
              required
              placeholder="New option"
            />
          </label>
          <button
            type="submit"
            className={buttonClass}
            disabled={optionMutation.isPending}
          >
            Add option
          </button>
        </form>
      </section>
      <section className="flex flex-col gap-3 rounded-lg border border-gray-200 p-4">
        <h2 className="text-xl font-semibold">Add a basket</h2>
        <form className="flex flex-col gap-3" onSubmit={addBasket}>
          <div className="grid gap-3 sm:grid-cols-3">
            <label className="flex flex-col gap-1 text-sm">
              Name
              <input name="name" className={inputClass} required />
            </label>
            <label className="flex flex-col gap-1 text-sm">
              Status
              <select
                name="status"
                className={inputClass}
                defaultValue={data.basket_status_options[0] ?? ""}
              >
                {data.basket_status_options.map((option) => (
                  <option key={option} value={option}>
                    {option}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1 text-sm">
              Location
              <select
                name="location"
                className={inputClass}
                defaultValue={data.location_options[0] ?? ""}
              >
                {data.location_options.map((option) => (
                  <option key={option} value={option}>
                    {option}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <button
            type="submit"
            className={buttonClass}
            disabled={createBasketMutation.isPending}
          >
            Add basket
          </button>
        </form>
      </section>
      <section className="flex flex-col gap-4">
        <h2 className="text-xl font-semibold">Laundry baskets</h2>
        {data.baskets.length === 0 ? (
          <p className="text-sm text-gray-600">No baskets yet.</p>
        ) : (
          data.baskets.map((basket) => (
            <BasketCard
              key={basket.id}
              basket={basket}
              basketStatusOptions={data.basket_status_options}
              locationOptions={data.location_options}
              pending={basketsPending}
              onUpdate={(id, changes) =>
                updateBasketMutation.mutate({ id, changes })
              }
              onStart={(input) => startCycleMutation.mutate(input)}
              onCollect={(cycleId) => collectCycleMutation.mutate(cycleId)}
            />
          ))
        )}
      </section>
    </main>
  );
};
