import { Star, StarHalf } from 'lucide-react';
import { useState } from 'react';
import { LabelEvidencePreview } from './LabelEvidencePreview';

const NUTRIENTS = {
  energy: 'Energy', saturated_fat: 'Saturated fat', total_sugars: 'Total sugars',
  sodium: 'Sodium', fibre: 'Dietary fibre', protein: 'Protein', added_sugars: 'Added sugars',
  trans_fat: 'Trans fat', fvnl: 'Qualifying fruit, vegetables, nuts and legumes',
};

const ALLERGEN_FINDINGS = {
  CONTAINS: 'Label says contains', MAY_CONTAIN: 'Label says may contain',
  INGREDIENT: 'Identified in the ingredient list', UNRESOLVED: 'Check the printed allergen information',
};

function FoodEvidence({ evidence, images }) {
  const [open, setOpen] = useState(false);
  if (!evidence?.length || !images?.length) return null;
  const sourceIds = [...new Set(evidence.map((item) => item.image_id))];
  return (
    <details className="food-evidence" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary>View label evidence</summary>
      {open && sourceIds.map((imageId) => (
        <LabelEvidencePreview
          key={imageId}
          uploadedImages={images.filter((image) => image.id === imageId)}
          sourceImageId={imageId}
          evidenceText={evidence.filter((item) => item.image_id === imageId).map((item) => item.text).join('\n')}
        />
      ))}
    </details>
  );
}

function IngredientList({ items }) {
  return (
    <ul className="food-ingredients">
      {items.map((item, index) => (
        <li key={`${index}-${item.printed}`}>
          <strong>{item.children.length ? item.name : item.printed}</strong>
          {item.ingredient ? (
            <div className="food-muted">
              {item.ingredient.name !== item.name && <span>{item.ingredient.name}. </span>}
              {item.ingredient.description}{' '}
              {item.ingredient.sources.map((source) => (
                <a key={source.title} href={source.url} target="_blank" rel="noreferrer">{source.title}</a>
              ))}
            </div>
          ) : (
            <div className="food-muted">{item.match_status === 'AMBIGUOUS' ? 'Identification uncertain' : 'Unidentified ingredient'}</div>
          )}
          {item.children.length > 0 && <IngredientList items={item.children} />}
        </li>
      ))}
    </ul>
  );
}

function RatingFactors({ analysis, images }) {
  const { score } = analysis;
  const explain = (entries, subtract) => Object.entries(entries).map(([key, points]) => {
    const nutrient = analysis.nutrition[key];
    const label = NUTRIENTS[key];
    const evidence = key === 'fvnl' ? analysis.ingredients.evidence : nutrient?.evidence;
    return (
      <li key={key}>
        <strong>{label}</strong>
        {nutrient?.per_100g && <span> · {nutrient.per_100g} {nutrient.unit} per 100 g</span>}
        <span> · {points ? `${subtract ? '−' : '+'}${points}` : '0'} {points === 1 ? 'point' : 'points'}</span>
        <FoodEvidence evidence={evidence} images={images} />
      </li>
    );
  });
  return (
    <section className="card card-body food-section">
      <h3 className="section-heading">Why this rating?</h3>
      <p>Energy, saturated fat, total sugars, and sodium contribute baseline points. Eligible ingredients and nutrients can offset those points.</p>
      <ul className="food-ingredients">
        {explain(score.baseline, false)}
        {explain(score.modifiers, true)}
      </ul>
      {!score.protein_eligible && <p>Protein points do not apply under this profile for the verified inputs.</p>}
      <a href={analysis.profile_url} target="_blank" rel="noreferrer">{analysis.profile_version} methodology</a>
    </section>
  );
}

export function FoodAssessment({ analysis, images, onAnalyze, busy }) {
  if (!analysis) return null;
  const { score, ingredients, allergens = [], reasons = [] } = analysis;
  const nutritionNotes = Object.entries(analysis.nutrition || {}).filter(([key, row]) =>
    score ? ['added_sugars', 'trans_fat'].includes(key) && row.status === 'VERIFIED' : row.per_100g || row.declared_value);
  const showLimits = Boolean(analysis.profile_version) || reasons.length > 0;
  return (
    <>
      <section className="card card-body food-section">
        <h3 className="section-heading">Ingredient Assessment</h3>
        {analysis.is_previous_attempt && <p className="food-muted">Saved assessment from a previous attempt.</p>}
        {score && (
          <div className="food-rating">
            <div className="food-stars" aria-hidden="true">
              {[1, 2, 3, 4, 5].map((star) => (
                star - score.stars === 0.5 ? <StarHalf key={star} fill="currentColor" size={20} /> :
                  <Star key={star} size={20} fill={star <= score.stars ? 'currentColor' : 'none'} />
              ))}
            </div>
            <strong className="tabular-nums">{score.stars} out of 5 stars</strong>
          </div>
        )}
        <p>{analysis.message}</p>
        {['NOT_ANALYZED', 'INSUFFICIENT_INFORMATION'].includes(analysis.status) && onAnalyze && (
          <button className="btn btn-secondary" type="button" onClick={onAnalyze} disabled={busy}>
            {busy ? 'Starting analysis…' : analysis.status === 'NOT_ANALYZED' ? 'Analyze saved images' : 'Rescan saved images'}
          </button>
        )}
        {ingredients?.items?.length > 0 && (
          <><h4>Ingredients on the label</h4><IngredientList items={ingredients.items} />
            <FoodEvidence evidence={ingredients.evidence} images={images} /></>
        )}
        {allergens.length > 0 && (
          <div className="food-allergens">
            <h4>Allergen information</h4>
            <ul className="food-ingredients">
              {allergens.map((item, index) => (
                <li key={`${item.kind}-${index}`}>
                  <strong>{ALLERGEN_FINDINGS[item.kind]}</strong>{item.names.length > 0 && <> · {item.names.join(', ')}</>}
                  <FoodEvidence evidence={item.evidence} images={images} />
                </li>
              ))}
            </ul>
          </div>
        )}
        {nutritionNotes.length > 0 && (
          <div>
            <h4>Nutrition on the label</h4>
            <ul className="food-ingredients">{nutritionNotes.map(([key, row]) => (
              <li key={key}>
                {NUTRIENTS[key]} · {row.qualification && 'up to '}
                {row.declared_value || row.per_100g} {row.declared_value ? row.printed_unit || '(unit unclear)' : row.unit} per 100 g
                {row.status !== 'VERIFIED' && <span className="food-muted"> · Check this reading</span>}
                <FoodEvidence evidence={row.evidence} images={images} />
              </li>
            ))}</ul>
          </div>
        )}
      </section>
      {score && <RatingFactors analysis={analysis} images={images} />}
      {showLimits && (
        <section className="card card-body food-section">
          <h3 className="section-heading">Assessment limitations</h3>
          {reasons.some((reason) => reason.message !== analysis.message) && (
            <ul className="food-ingredients">
              {reasons.filter((reason) => reason.message !== analysis.message).map((reason) => (
                <li key={reason.code}>{reason.message}</li>
              ))}
            </ul>
          )}
          <p className="food-muted">Check the original package for allergen information. The nutrition estimate does not establish product safety or legal compliance.</p>
        </section>
      )}
    </>
  );
}
