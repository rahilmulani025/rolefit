import { ApiError, apiRequest } from "@/lib/api-client";

export const careerStages = [
  { value: "student", label: "Student" },
  { value: "fresh_graduate", label: "Fresh graduate" },
  { value: "early_career_professional", label: "Early-career professional" },
  { value: "working_professional", label: "Working professional" },
  { value: "other", label: "Other" },
] as const;

export type CareerStage = typeof careerStages[number]["value"];
type Profile = {
  id: string;
  full_name: string | null;
  career_stage: CareerStage | null;
  created_at: string;
  updated_at: string;
};
type ProfilePatch = { full_name: string; career_stage: CareerStage | null };

export function isCareerStage(value: unknown): value is CareerStage {
  return careerStages.some((stage) => stage.value === value);
}

function decodeProfile(value: unknown): Profile {
  if (
    typeof value !== "object" || value === null ||
    !("id" in value) || typeof value.id !== "string" ||
    !("full_name" in value) || (value.full_name !== null && typeof value.full_name !== "string") ||
    !("career_stage" in value) || (value.career_stage !== null && !isCareerStage(value.career_stage)) ||
    !("created_at" in value) || typeof value.created_at !== "string" ||
    !("updated_at" in value) || typeof value.updated_at !== "string"
  ) throw new Error("Unexpected profile response");
  return {
    id: value.id, full_name: value.full_name, career_stage: value.career_stage,
    created_at: value.created_at, updated_at: value.updated_at,
  };
}

export function getProfile(accessToken: string, signal?: AbortSignal): Promise<Profile> {
  if (!accessToken) throw new ApiError(401);
  return apiRequest("profile", decodeProfile, { accessToken, signal });
}

export function saveProfile(accessToken: string, json: ProfilePatch, signal?: AbortSignal): Promise<Profile> {
  if (!accessToken) throw new ApiError(401);
  return apiRequest("profile", decodeProfile, { accessToken, json, signal });
}

export type { Profile };
