# Slide Themes

## Theme Format
Themes are JSON files stored in `~/.deck-me/themes/` or built-in.

```json
{
  "name": "theme-id",
  "displayName": "Theme Display Name",
  "colors": {
    "background": "#hex",
    "text": "#hex",
    "accent": "#hex",
    "secondary": "#hex"
  },
  "fonts": {
    "heading": "Font Family",
    "body": "Font Family",
    "mono": "Font Family"
  },
  "spacing": {
    "slide-padding": "60px",
    "element-gap": "24px"
  },
  "transitions": {
    "slide": "slide | fade | convex | concave | zoom",
    "speed": "default | fast | slow"
  }
}
```

## Built-in Themes

### modern-dark
Dark background with vibrant accent colors. Best for tech and creative topics.

### modern-light
Clean white background with subtle colors. Best for business and academic.

### corporate
Professional blue tones with serif accents. Best for enterprise presentations.

### academic
Classic serif fonts with muted colors. Best for educational content.

### creative
Bold gradients and playful typography. Best for marketing and design topics.

## Custom Themes
Users can create custom themes via Settings → Themes → Create New.
