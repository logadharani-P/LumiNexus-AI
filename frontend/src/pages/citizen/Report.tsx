import { useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Camera, LocateFixed, Loader2, MapPin, UploadCloud } from "lucide-react";
import { api, apiError } from "../../api/client";
import { MapView } from "../../components/MapView";
import { Badge, Button, Card, CardTitle, Spinner } from "../../components/ui";

const categories = [
  { value: "no_light", label: "Not working / dark" },
  { value: "partial_light", label: "Partial / dim light" },
  { value: "flicker", label: "Flicker or flashing" },
  { value: "pole_damage", label: "Pole damage / leaning" },
  { value: "wiring", label: "Wiring / exposed cable" },
  { value: "other", label: "Other" },
];

export function CitizenReport() {
  const navigate = useNavigate();
  const fileRef = useRef<HTMLInputElement | null>(null);
  const [locationText, setLocationText] = useState("");
  const [latitude, setLatitude] = useState<number | null>(null);
  const [longitude, setLongitude] = useState<number | null>(null);
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState("no_light");
  const [language, setLanguage] = useState("en");
  const [photo, setPhoto] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<{ id: string; code: string; duplicate: boolean; status?: string } | null>(null);

  const onMapClick = (lat: number, lng: number) => {
    setLatitude(lat);
    setLongitude(lng);
    if (!locationText) setLocationText(`GPS ${lat.toFixed(5)}, ${lng.toFixed(5)}`);
  };

  const useCurrentLocation = () => {
    if (!navigator.geolocation) {
      setError("Geolocation is not available in this browser.");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setLatitude(position.coords.latitude);
        setLongitude(position.coords.longitude);
        setLocationText(`GPS ${position.coords.latitude.toFixed(5)}, ${position.coords.longitude.toFixed(5)}`);
        setError(null);
      },
      () => setError("Location permission was denied. You can type an area or landmark instead."),
      { enableHighAccuracy: true, timeout: 10000 },
    );
  };

  const onPhoto = (file: File | null) => {
    setPhoto(file);
    setPreview(file ? URL.createObjectURL(file) : null);
  };

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    if (description.trim().length < 10) {
      setError("Please describe the fault in at least 10 characters.");
      return;
    }
    if (!locationText.trim()) {
      setError("Please provide a location or pick a point on the map.");
      return;
    }
    setSubmitting(true);
    try {
      let photoUrl: string | undefined;
      if (photo) {
        const form = new FormData();
        form.append("file", photo);
        const upload = await api.post("/uploads", form, { headers: { "Content-Type": "multipart/form-data" } });
        photoUrl = upload.data.file_url;
      }
      const { data } = await api.post("/complaints", {
        location_text: locationText,
        description,
        category,
        language,
        latitude: latitude ?? undefined,
        longitude: longitude ?? undefined,
        photo_url: photoUrl,
      });
      const complaint = data.complaint ?? data;
      setCreated({
        id: complaint.id,
        code: complaint.code,
        duplicate: Boolean(data.duplicate),
        status: complaint.status,
      });
    } catch (err) {
      setError(apiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  if (created) {
    return (
      <Card className="mx-auto max-w-xl text-center">
        <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-full bg-emerald-500/15 text-emerald-300">
          <MapPin className="h-7 w-7" />
        </div>
        <h1 className="font-display text-2xl font-semibold text-white">
          {created.duplicate ? "Complaint already exists" : "Complaint registered"}
        </h1>
        <p className="mt-2 text-slate-400">
          {created.duplicate
            ? `An open complaint for this streetlight already exists: ${created.code} (status: ${created.status ?? "unknown"}). No duplicate was created.`
            : `Your complaint ${created.code} has been received and matched to a streetlight. The assistant or municipal queue will assign an employee.`}
        </p>
        <div className="mt-5 flex justify-center gap-3">
          <Button onClick={() => navigate("/citizen/complaints")}>View my complaints</Button>
          <Button variant="secondary" onClick={() => setCreated(null)}>
            Report another
          </Button>
        </div>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-3xl font-semibold text-white">Report a streetlight fault</h1>
        <p className="mt-1 text-slate-400">
          Describe what you see, pick the location, and optionally add a photo. A photo helps but
          does not replace municipal verification.
        </p>
      </div>

      <div className="grid gap-4 lg:grid-cols-[1.2fr_0.8fr]">
        <Card>
          <CardTitle action={<Badge tone="blue">Location</Badge>}>Where is it?</CardTitle>
          <div className="space-y-3">
            <div>
              <label className="mb-1 block text-sm font-medium text-slate-300" htmlFor="location">
                Landmark or area
              </label>
              <input
                id="location"
                value={locationText}
                onChange={(event) => setLocationText(event.target.value)}
                placeholder="Gandhipuram Signal, Coimbatore"
                className="w-full rounded-xl border border-white/10 bg-night-900 px-3 py-2.5 text-white focus:border-brand-500 focus:outline-none"
              />
            </div>
            <div className="flex flex-wrap gap-2">
              <Button variant="secondary" size="sm" onClick={useCurrentLocation}>
                <LocateFixed className="h-4 w-4" /> Use my location
              </Button>
              <Badge tone={latitude !== null ? "green" : "slate"}>
                {latitude !== null && longitude !== null
                  ? `Selected ${latitude.toFixed(4)}, ${longitude.toFixed(4)}`
                  : "No map point selected"}
              </Badge>
            </div>
            <MapView streetlights={[]} height="320px" onClick={onMapClick} />
            <p className="flex items-center gap-1.5 text-xs text-slate-500">
              <MapPin className="h-3.5 w-3.5" /> Click the map to drop a pin at the fault location.
            </p>
          </div>
        </Card>

        <Card>
          <CardTitle>What is wrong?</CardTitle>
          <form onSubmit={submit} className="space-y-3">
            <div>
              <label className="mb-1 block text-sm font-medium text-slate-300" htmlFor="category">
                Category
              </label>
              <select
                id="category"
                value={category}
                onChange={(event) => setCategory(event.target.value)}
                className="w-full rounded-xl border border-white/10 bg-night-900 px-3 py-2.5 text-white focus:border-brand-500 focus:outline-none"
              >
                {categories.map((item) => (
                  <option key={item.value} value={item.value}>
                    {item.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-slate-300" htmlFor="description">
                Description
              </label>
              <textarea
                id="description"
                value={description}
                onChange={(event) => setDescription(event.target.value)}
                required
                minLength={10}
                rows={4}
                placeholder="The streetlight near the signal has been dark for two days."
                className="w-full resize-none rounded-xl border border-white/10 bg-night-900 px-3 py-2.5 text-white focus:border-brand-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-slate-300" htmlFor="language">
                Language
              </label>
              <select
                id="language"
                value={language}
                onChange={(event) => setLanguage(event.target.value)}
                className="w-full rounded-xl border border-white/10 bg-night-900 px-3 py-2.5 text-white focus:border-brand-500 focus:outline-none"
              >
                <option value="en">English</option>
                <option value="ta">Tamil</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-slate-300" htmlFor="photo">
                Photo (optional)
              </label>
              <input
                id="photo"
                ref={fileRef}
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={(event) => onPhoto(event.target.files?.[0] ?? null)}
                className="w-full text-sm text-slate-400 file:mr-3 file:rounded-lg file:border-0 file:bg-night-700 file:px-3 file:py-1.5 file:text-white"
              />
              {preview ? (
                <div className="mt-2 flex items-start gap-3">
                  <img src={preview} alt="Preview" className="h-20 w-20 rounded-lg border border-white/10 object-cover" />
                  <div className="text-xs text-slate-400">
                    <p>{photo?.name}</p>
                    <p>{photo ? `${(photo.size / 1024).toFixed(0)} KB` : ""}</p>
                    <button type="button" className="text-rose-300 hover:text-rose-200" onClick={() => onPhoto(null)}>
                      Remove
                    </button>
                  </div>
                </div>
              ) : (
                <p className="mt-1 flex items-center gap-1.5 text-xs text-slate-500">
                  <UploadCloud className="h-3.5 w-3.5" /> JPEG, PNG or WebP, up to 8 MB.
                </p>
              )}
            </div>
            {error ? <p className="text-sm text-rose-300">{error}</p> : null}
            <Button type="submit" size="lg" className="w-full" disabled={submitting}>
              {submitting ? <Spinner /> : <>Submit complaint</>}
            </Button>
          </form>
        </Card>
      </div>

      </div>
  );
}