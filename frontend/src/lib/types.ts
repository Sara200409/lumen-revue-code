export type Niveau = "debutant" | "etudiant" | "confirme" | "enseignant";
export type Certitude = "elevee" | "moyenne" | "faible";
export type TypeConstat = "erreur" | "mauvaise_pratique" | "probleme_potentiel" | "hors_portee";
export type Severite = "critique" | "majeure" | "mineure" | "info";
export type Priorite = "elevee" | "moyenne" | "faible";

export interface Constat {
  id: string;
  code: string;
  type: TypeConstat;
  titre: string;
  description: string;
  ligne: number;
  fin_ligne: number;
  colonne: number | null;
  certitude: Certitude;
  severite: Severite;
  source: "analyse_statique" | "analyseur_syntaxique" | "ruff" | "llm" | string;
  critere: string;
  symbole: string | null;
  extra: Record<string, unknown>;
}

export interface Reference {
  id: string | null;
  titre: string;
  source: string;
  url: string | null;
  extrait: string;
}

export interface Recommandation {
  id: string;
  priorite: Priorite;
  action: string;
  lignes: number[];
  constats_lies: string[];
  type_constat: TypeConstat;
  critere: string;
  appliquee: boolean;
  avant: string;
  source?: string;
  justification: {
    constat: string;
    raison: string;
    benefice: string;
    reference: Reference | null;
    confiance: Certitude;
  };
}

export interface Critere {
  nom: string;
  note: number;
  appreciation: string;
  commentaire: string;
  commentaire_modele?: string;
  note_modele?: number;
  constats: string[];
}

export interface Etape {
  ligne: number;
  fin_ligne: number;
  texte: string;
  profondeur: number;
}

export interface TraceStep {
  ligne: number;
  code: string;
  variables: Record<string, string>;
  note: string | null;
}

export interface Trace {
  fonction: string;
  entree: string;
  resultat: string | null;
  erreur: string | null;
  ligne_erreur?: number;
  etapes: TraceStep[];
  tronque: boolean;
  sorties: string[];
  resume: string;
  cas_limite?: { entree: string; resultat: string | null; erreur: string | null; ligne?: number };
}

export interface Explication {
  resume: string;
  intention: string | null;
  confiance_intention: Certitude;
  details: {
    type: string;
    titre: string;
    lignes: [number, number];
    texte: string;
    intention: string | null;
    confiance: Certitude;
    etapes: Etape[];
  }[];
  traces: Trace[];
  concepts: { mot: string; definition: string }[];
  points_cles: string[];
  resume_modele?: string;
  intention_modele?: string;
  details_modele?: { titre: string; texte: string; lignes: number[] | null }[];
}

export interface Changement {
  description: string;
  lignes: number[];
  constat: string | null;
  comportement: string | null;
}

export interface TestRun {
  erreur_chargement: string | null;
  tests: { nom: string; statut: "reussi" | "echec" | "erreur"; message: string | null; duree_ms?: number }[];
  reussis: number;
  total: number;
  mode?: string;
  sortie?: string;
}

export interface PipelineStep {
  etape: string;
  statut: "en_cours" | "termine" | "ignore" | "erreur";
  resume: string;
  duree_ms: number | null;
}

export interface Rapport {
  id: string;
  cree_le: string;
  provisoire: boolean;
  niveau: Niveau;
  moteur: {
    id: string;
    nom: string;
    modele: string;
    repli: boolean;
    duree_ms?: number;
    jetons?: { entree: number; sortie: number };
    hybride?: boolean;
    mode?: string;
  };
  code: string;
  syntaxe_valide: boolean;
  erreur_syntaxe: { ligne: number; colonne: number; message: string; explication: string } | null;
  structure: {
    fonctions: {
      nom: string; qualifie: string; ligne: number; fin_ligne: number; nb_lignes: number;
      parametres: { nom: string; annotation: string | null; defaut: string | null }[];
      retour: string | null; docstring: string | null; complexite: number; imbrication: number;
      recursive: boolean; boucles: number; conditions: number;
    }[];
    classes: { nom: string; ligne: number; methodes: unknown[]; bases: string[] }[];
    imports: { module: string; ligne: number; noms: string[] }[];
    boucles: number;
    conditions: number;
    try: number;
    comprehensions: number;
    returns: number;
  };
  metriques: {
    lignes: number; lignes_code: number; commentaires: number; ratio_commentaires: number;
    complexite_moyenne: number; complexite_max: number; indice_maintenabilite: number;
    nb_fonctions: number; nb_classes: number;
    halstead: { volume: number; difficulte: number; effort: number };
  };
  explication: Explication;
  constats: Constat[];
  compte_constats: Partial<Record<TypeConstat, number>>;
  evaluation: {
    criteres: Record<string, Critere>;
    score_global: number;
    grade: string;
    synthese: string;
    avertissement: string;
  };
  recommandations: Recommandation[];
  code_ameliore: string | null;
  versions: { expert?: string; modele?: string };
  changements: Changement[];
  changements_de_comportement: string[];
  diff: { unifie: string; ajoutees: number; supprimees: number; similarite: number } | null;
  apres: {
    score_global: number; grade: string; criteres: Record<string, number>; constats: number;
    constats_restants: { code: string; titre: string; ligne: number }[];
  } | null;
  verification: Record<string, boolean | null>;
  tests: {
    active: boolean;
    raison?: string;
    original?: TestRun;
    ameliore?: TestRun | null;
    comparaison?: { regressions: string[]; corriges: string[]; comportement_preserve: boolean } | null;
  } | null;
  regles_utilisees: {
    id: string; titre: string; source: string; url: string; contenu: string; score: number;
    methode: string; constats: string[];
  }[];
  prompt: { apercu: string; taille: number; regles: string[]; mode?: string | null };
  fusion_modele: {
    constats_ajoutes: number; recommandations_ajoutees: number; champs_valides: string[];
    code_modele?: boolean; changements_modele?: string[]; comportement_modele?: string[];
  } | null;
  analyse: { ruff: string | null; compte: Record<string, number> };
  avertissements: string[];
  limites: string[];
  pipeline: PipelineStep[];
  duree_ms: number;
}

export interface Moteur {
  id: string;
  nom: string;
  description: string;
  disponible: boolean;
  modele?: string;
  raison?: string;
}

export interface Exemple {
  id: string;
  titre: string;
  description: string;
  niveau: Niveau;
  code: string;
  tests: string;
}

export type StreamEvent =
  | { type: "debut"; etapes: { id: string; nom: string; description: string }[] }
  | ({ type: "etape" } & PipelineStep)
  | { type: "llm_debut"; modele: string; fournisseur: string; mode: string; caracteres: number }
  | { type: "jetons"; n: number; texte: string; duree_ms: number }
  | { type: "resultat"; rapport: Rapport }
  | { type: "erreur"; message: string };
