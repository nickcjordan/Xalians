import React from 'react';

/**
 * The objective, as an object.
 *
 * The flag was a single rotated SVG glyph doing two jobs: pasted on the floor
 * it read as an icon, and pasted on a carrier it read as a sticker hovering
 * beside the creature. This is a standard instead - a brass pole planted in
 * the square with a cloth that actually moves. The cloth is the only part in
 * the flag's colour, and it is allowed to be loud: the flag is the one
 * objective in the game, and colour is what this design system spends on
 * things that matter.
 *
 * `carried` mounts the same standard against a carrier's flank: shorter,
 * heeled over, cloth snapping harder - a thing being run somewhere rather
 * than a thing standing somewhere.
 */
class DuelFlagStandard extends React.Component {
	render() {
		const { color, carried, className } = this.props;
		return (
			<span
				className={`duel-standard ${carried ? 'duel-standard--carried' : ''} ${className || ''}`}
				style={{ '--flag': color }}>
				<span className="duel-standard-pole" />
				<span className="duel-standard-cloth" />
			</span>
		);
	}
}

export default DuelFlagStandard;
