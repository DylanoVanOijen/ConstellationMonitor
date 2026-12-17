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

export interface ArchitectureVersion {
  id: number;
  name: string;
  status: ArchitectureVersionStatus;
  valid_from: string | null;
  valid_until: string | null;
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

export interface OrbitalShell {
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

export interface OrbitalPlane {
  id: number;
  shell_id: number;
  plane_number: number;
  raan_deg: number | null;
  inclination_deg: number | null;
  argument_of_perigee_deg: number | null;
  mean_anomaly_offset_deg: number | null;
  planned_satellite_count: number | null;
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
