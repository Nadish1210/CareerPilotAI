export interface User { id: string; username: string; full_name?: string; email?: string; phone?: string; headline?: string; bio?: string; avatar_path?: string | null; role: "user" | "admin"; is_active: boolean; created_at: string; last_login_at?: string }
export interface Personal { full_name?: string; title?: string; email?: string; phone?: string; location?: string; links?: string }
export type Sections = Record<string, any[]>;
export interface CV { id?: string; title: string; template_id: string; personal: Personal; settings: { margin: number }; sections: Sections; photo_path?: string | null }
export const SECTION_KEYS = ["summary", "experience", "education", "skills", "projects", "certifications", "languages", "achievements"] as const;
export const emptySections = (): Sections => ({ summary: [], experience: [], education: [], skills: [], projects: [], certifications: [], languages: [], achievements: [] });
export const emptyCV = (): CV => ({ title: "My CV", template_id: "modern", personal: {}, settings: { margin: 18 }, sections: emptySections() });
