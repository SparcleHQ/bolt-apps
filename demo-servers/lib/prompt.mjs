// Shared prompt helpers for local Bolt demo servers.

const COLLABORATOR_MARKER = 'Here is their message:';

/** Strip Bolt's first-turn ACP collaborator preamble so demo servers echo the user's message. */
export function stripCollaboratorPreamble(text) {
	if (typeof text !== 'string') return '';
	const trimmed = text.trim();
	if (trimmed.startsWith('You are acting as a collaborator inside Bolt')) {
		const idx = trimmed.indexOf(COLLABORATOR_MARKER);
		if (idx !== -1) {
			return trimmed.slice(idx + COLLABORATOR_MARKER.length).trim();
		}
	}
	return trimmed;
}
