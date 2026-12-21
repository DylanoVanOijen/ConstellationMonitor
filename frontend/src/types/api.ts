export interface ConstellationCategory {
  id: number;
  name: string;
  slug: string;
}

export interface Constellation {
  id: number;
  name: string;
  slug: string;
  operator: string | null;
  description: string | null;
  website: string | null;
  category: ConstellationCategory;
}

export interface ConstellationCreate {
  name: string;
  category_id: number;
  operator?: string | null;
  description?: string | null;
  website?: string | null;
}

export interface ConstellationUpdate {
  name?: string;
  operator?: string | null;
  description?: string | null;
  website?: string | null;
}

export type ArchitectureVersionStatus =
  | "draft"
  | "announced"
  | "planned"
  | "operational"
  | "superseded";

// Architecture versions: the public response (GET /api/...) has no internal notes;
// the admin response (GET /api/admin/... and mutations) has them.
// Separate interfaces on purpose: an admin-only field must never leak
// into the public type through a shared base.
export interface PublicArchitectureVersion {
  id: number;
  name: string;
  status: ArchitectureVersionStatus;
  valid_from: string | null;
  valid_until: string | null;
}

export interface AdminArchitectureVersion {
  id: number;
  name: string;
  status: ArchitectureVersionStatus;
  valid_from: string | null;
  valid_until: string | null;
  /** Internal admin note: never part of a public response. */
  notes: string | null;
}

export interface ArchitectureVersionCreate {
  name: string;
  valid_from?: string | null;
  valid_until?: string | null;
  notes?: string | null;
}

export interface ArchitectureVersionUpdate {
  name?: string;
  valid_from?: string | null;
  valid_until?: string | null;
  notes?: string | null;
}

export interface ArchitectureVersionStatusUpdate {
  status: ArchitectureVersionStatus;
}

// Orbital shells: the public response (GET /api/...) has no internal notes;
// the admin response (GET /api/admin/... and mutations) has them.
// Separate interfaces on purpose: an admin-only field must never leak
// into the public type through a shared base.
export interface PublicOrbitalShell {
  id: number;
  architecture_version_id: number;
  name: string;
  altitude_km: number | null;
  inclination_deg: number | null;
  eccentricity: number | null;
  orbit_type: string | null;
  plane_count: number | null;
  satellites_per_plane: number | null;
  planned_satellite_count: number | null;
  raan_spacing_deg: number | null;
  mean_anomaly_spacing_deg: number | null;
}

export interface AdminOrbitalShell {
  id: number;
  architecture_version_id: number;
  name: string;
  altitude_km: number | null;
  inclination_deg: number | null;
  eccentricity: number | null;
  orbit_type: string | null;
  plane_count: number | null;
  satellites_per_plane: number | null;
  planned_satellite_count: number | null;
  raan_spacing_deg: number | null;
  mean_anomaly_spacing_deg: number | null;
  /** Internal admin note: never part of a public response. */
  notes: string | null;
}

export interface OrbitalShellCreate {
  name: string;
  altitude_km?: number | null;
  inclination_deg?: number | null;
  eccentricity?: number | null;
  orbit_type?: string | null;
  plane_count?: number | null;
  satellites_per_plane?: number | null;
  planned_satellite_count?: number | null;
  raan_spacing_deg?: number | null;
  mean_anomaly_spacing_deg?: number | null;
  notes?: string | null;
}

export interface OrbitalShellUpdate {
  name?: string;
  altitude_km?: number | null;
  inclination_deg?: number | null;
  eccentricity?: number | null;
  orbit_type?: string | null;
  plane_count?: number | null;
  satellites_per_plane?: number | null;
  planned_satellite_count?: number | null;
  raan_spacing_deg?: number | null;
  mean_anomaly_spacing_deg?: number | null;
  notes?: string | null;
}

// Orbital planes: the public response (GET /api/...) has no internal notes;
// the admin response (GET /api/admin/... and mutations) has them.
// Separate interfaces on purpose: an admin-only field must never leak
// into the public type through a shared base.
export interface PublicOrbitalPlane {
  id: number;
  shell_id: number;
  plane_number: number;
  raan_deg: number | null;
  inclination_deg: number | null;
  argument_of_perigee_deg: number | null;
  mean_anomaly_offset_deg: number | null;
  planned_satellite_count: number | null;
}

export interface AdminOrbitalPlane {
  id: number;
  shell_id: number;
  plane_number: number;
  raan_deg: number | null;
  inclination_deg: number | null;
  argument_of_perigee_deg: number | null;
  mean_anomaly_offset_deg: number | null;
  planned_satellite_count: number | null;
  /** Internal admin note: never part of a public response. */
  notes: string | null;
}

export interface OrbitalPlaneCreate {
  plane_number: number;
  raan_deg?: number | null;
  inclination_deg?: number | null;
  argument_of_perigee_deg?: number | null;
  mean_anomaly_offset_deg?: number | null;
  planned_satellite_count?: number | null;
  notes?: string | null;
}

export interface OrbitalPlaneUpdate {
  plane_number?: number;
  raan_deg?: number | null;
  inclination_deg?: number | null;
  argument_of_perigee_deg?: number | null;
  mean_anomaly_offset_deg?: number | null;
  planned_satellite_count?: number | null;
  notes?: string | null;
}

export interface Satellite {
  id: number;
  norad_catalog_id: number | null;
  name: string;
  international_designator: string | null;
  object_type: string | null;
  launch_date: string | null;
  decay_date: string | null;
  generation_id: number | null;
  generation: SatelliteGenerationSummary | null;
}

// Cursor pages of GET /api/satellites and GET /api/admin/satellites.
// Mirror SatellitePublicPageResponse / SatelliteAdminPageResponse in
// backend/app/schemas/satellite.py: separate contracts, no total count.
// next_cursor is opaque: pass it back unchanged; null on the last page.
export interface SatellitePublicPage {
  items: Satellite[];
  next_cursor: string | null;
}

export interface SatelliteAdminPage {
  items: Satellite[];
  next_cursor: string | null;
}

/** Query parameters for a satellite page (backend/app/pagination.py). */
export interface SatellitePageParams {
  /** 1 to 200; 50 when omitted. */
  limit?: number;
  /** next_cursor of the previous page; omitted for the first page. */
  cursor?: string | null;
}

// Mirrors backend/app/schemas/satellite_assignment.py.
export type SatelliteAssignmentCertainty = "confirmed" | "inferred" | "unknown";

export type SatelliteAssignmentMethod =
  | "manual"
  | "external_import"
  | "automated_inference";

// Satellite assignments: the public response (GET /api/...) has no internal notes;
// the admin response (GET /api/admin/... and mutations) has them.
// Separate interfaces on purpose: an admin-only field must never leak
// into the public type through a shared base.
export interface PublicSatelliteAssignment {
  id: number;
  satellite_id: number;
  shell_id: number;
  plane_id: number | null;
  status: string;
  valid_from: string;
  valid_until: string | null;
  certainty: SatelliteAssignmentCertainty;
  source_id: number | null;
  assignment_method: SatelliteAssignmentMethod | null;
  created_at: string | null;
}

export interface AdminSatelliteAssignment {
  id: number;
  satellite_id: number;
  shell_id: number;
  plane_id: number | null;
  status: string;
  valid_from: string;
  valid_until: string | null;
  /** Internal admin note: never part of a public response. */
  notes: string | null;
  certainty: SatelliteAssignmentCertainty;
  source_id: number | null;
  assignment_method: SatelliteAssignmentMethod | null;
  created_at: string | null;
}

// Satellite generations: a technical spacecraft series of one
// constellation, independent of architecture versions (orbital design).
// Mirrors backend/app/schemas/satellite_generation.py. Dates are
// calendar dates (YYYY-MM-DD), not timestamps.

export interface SatelliteGeneration {
  id: number;
  constellation_id: number;
  name: string;
  designation: string | null;
  manufacturer: string | null;
  description: string | null;
  valid_from: string | null;
  valid_until: string | null;
  source_id: number | null;
  created_at: string;
  satellite_count: number;
}

export interface SatelliteGenerationSummary {
  id: number;
  constellation_id: number;
  name: string;
  designation: string | null;
}

export interface SatelliteGenerationCreate {
  constellation_id: number;
  name: string;
  designation?: string | null;
  manufacturer?: string | null;
  description?: string | null;
  valid_from?: string | null;
  valid_until?: string | null;
  source_id?: number | null;
}

// constellation_id cannot be changed after creation.
export interface SatelliteGenerationUpdate {
  name?: string;
  designation?: string | null;
  manufacturer?: string | null;
  description?: string | null;
  valid_from?: string | null;
  valid_until?: string | null;
  source_id?: number | null;
}

export interface Organization {
  id: number;
  name: string;
  organization_type: string | null;
  country_code: string | null;
  website: string | null;
  description: string | null;
}

export interface Source {
  id: number;
  name: string;
  source_type: string;
  url: string | null;
  description: string | null;
  created_at: string;
}

// Public dashboard counts (GET /api/stats). Mirrors
// backend/app/schemas/stats.py; there is no admin counterpart.
export interface PublicStats {
  constellations: number;
  satellites: number;
  organizations: number;
  sources: number;
}

// Authentication. Mirrors backend/app/schemas/auth.py exactly.

export interface LoginRequest {
  email: string;
  password: string;
}

export interface AuthenticatedUser {
  id: number;
  email: string;
  role: string;
}

export interface SessionInfo {
  user: AuthenticatedUser;
  csrf_token: string;
  expires_at: string;
  idle_expires_at: string;
}
